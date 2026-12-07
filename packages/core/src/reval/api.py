"""FastAPI control plane and packaged Studio server for Reval."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from reval.discovery import OpenAICompatibleExtractor
from reval.graph import StoreLockedError
from reval.models import (
    AuthorityLevel,
    DecisionStatus,
    DependencySemantics,
    DependencySpec,
    HistoricalMode,
    RetrievalPolicy,
)
from reval.owner import (
    WorkspaceOwner,
    remove_server_metadata,
    write_server_metadata,
)
from reval.sentinel import SentinelWatcher, sync_workspace_sources


class DependencyInput(BaseModel):
    target_id: str = Field(min_length=1)
    semantics: DependencySemantics = DependencySemantics.REQUIRES


class SourceUpdateBody(BaseModel):
    uri: str = Field(min_length=1)
    content: str
    title: str | None = None


class RememberClaimBody(BaseModel):
    claim_id: str = Field(min_length=1, max_length=128)
    subject: str = Field(min_length=1)
    predicate: str = Field(min_length=1)
    object_value: str = Field(min_length=1)
    statement: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    kind: str = "fact"
    environment: str = "production"
    verification_policy: str = "strict"
    depends_on: list[DependencyInput] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    authority: AuthorityLevel = AuthorityLevel.SECONDARY
    section_hint: str | None = None
    required_evidence: int = Field(default=1, ge=1, le=10)


class RecordDecisionBody(BaseModel):
    decision_id: str = Field(min_length=1, max_length=128)
    summary: str = Field(min_length=1)
    used_claims: list[str] = Field(min_length=1)
    execution_status: DecisionStatus = DecisionStatus.PROPOSED
    owner: str = "agent"


class RepairClaimBody(BaseModel):
    new_statement: str = Field(min_length=1)
    new_object_value: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    new_claim_id: str | None = None
    resolution_note: str = ""
    actor: str = "operator"
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    authority: AuthorityLevel | None = None
    section_hint: str | None = None


class ResolveDisputeBody(BaseModel):
    resolution_note: str = Field(min_length=1)
    actor: str = Field(min_length=1)
    evidence_source_id: str | None = None
    target_conflict_ids: list[str] | None = None


class RemediateDecisionBody(BaseModel):
    actor: str = Field(min_length=1)
    remediation_note: str = Field(min_length=1)
    action_taken: str = Field(min_length=1)


class RevalidateClaimBody(BaseModel):
    reason: str = "Manual revalidation requested"
    actor: str = "operator"


class DiscoverBody(BaseModel):
    paths: list[str] = Field(default_factory=list)
    preview: bool = False
    from_sources: bool = False
    use_ai: bool = False


class CandidateUpdateBody(BaseModel):
    statement: str | None = None
    object_value: str | None = None
    section_hint: str | None = None
    proposed_dependencies: list[dict[str, Any]] | None = None


class CandidateAcceptBody(BaseModel):
    actor: str = Field(default="operator", min_length=1)
    verification_policy: str = "strict"
    statement: str | None = None
    object_value: str | None = None
    claim_id: str | None = None
    approve_dependencies: bool = False
    approved_dependencies: list[DependencyInput] | None = None
    required_evidence: int = Field(default=1, ge=1, le=10)
    as_unverified: bool = False


class CandidateRejectBody(BaseModel):
    actor: str = Field(default="operator", min_length=1)
    reason: str = "Rejected during review"


def resolve_studio_dist(explicit_dir: str | Path | None = None) -> Path | None:
    """Locate compiled Studio static assets either in package data or local repo checkout."""
    candidates: list[Path] = []
    if explicit_dir:
        candidates.append(Path(explicit_dir))
    pkg_dist = Path(__file__).resolve().parent / "_studio_dist"
    candidates.append(pkg_dist)
    # Repository checkout fallback (packages/core/src/reval/api.py -> repo root -> apps/studio/dist)
    resolved_self = Path(__file__).resolve()
    if len(resolved_self.parents) > 4:
        repo_dist = resolved_self.parents[4] / "apps" / "studio" / "dist"
        candidates.append(repo_dist)

    for candidate in candidates:
        if candidate.is_dir() and (candidate / "index.html").is_file():
            return candidate
    return None


def _default_allowed_origins(host: str, port: int, extra: list[str] | None = None) -> list[str]:
    origins = {
        f"http://127.0.0.1:{port}",
        f"http://localhost:{port}",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    }
    if host not in {"127.0.0.1", "localhost", "::1"}:
        origins.add(f"http://{host}:{port}")
    for item in extra or []:
        origins.add(item.rstrip("/"))
    return sorted(origins)


def create_app(
    database: str | Path = "data/reval.rl",
    *,
    workspace_id: str = "engineering",
    owner: WorkspaceOwner | None = None,
    watch_paths: list[str | Path] | None = None,
    workspace_root: str | Path | None = None,
    static_dir: str | Path | None = None,
    host: str = "127.0.0.1",
    port: int = 8787,
    api_token: str | None = None,
    allowed_origins: list[str] | None = None,
    write_discovery_sidecar: bool = True,
) -> FastAPI:
    """Create the FastAPI control-plane application owning a single Relate store."""
    origins = _default_allowed_origins(host, port, allowed_origins)
    studio_dir = resolve_studio_dist(static_dir)
    external_owner = owner is not None
    state: dict[str, Any] = {
        "owner": owner,
        "watcher": None,
        "server_token": api_token,
    }

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        active_owner = state["owner"]
        if active_owner is None:
            active_owner = WorkspaceOwner(database, workspace_id=workspace_id)
            state["owner"] = active_owner
        if write_discovery_sidecar and str(database) != ":memory:" and not external_owner:
            _, tok = write_server_metadata(
                database,
                url=f"http://{host}:{port}",
                workspace_id=workspace_id,
                token=api_token,
            )
            state["server_token"] = api_token or tok
        if watch_paths:
            root = Path(workspace_root or ".").resolve()
            watcher = SentinelWatcher(active_owner, workspace_root=root, watch_paths=watch_paths)
            watcher.start()
            state["watcher"] = watcher
        try:
            yield
        finally:
            if state["watcher"] is not None:
                state["watcher"].stop()
                state["watcher"] = None
            if write_discovery_sidecar and str(database) != ":memory:" and not external_owner:
                remove_server_metadata(database)
            if not external_owner and state["owner"] is not None:
                state["owner"].close()
                state["owner"] = None

    app = FastAPI(
        title="Reval Control Plane API",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-Reval-Client", "X-Reval-Token", "Authorization"],
    )

    @app.exception_handler(ValueError)
    async def _value_error_handler(_: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"error": str(exc), "code": "validation_error"})

    @app.exception_handler(PermissionError)
    async def _perm_error_handler(_: Request, exc: PermissionError) -> JSONResponse:
        return JSONResponse(status_code=403, content={"error": str(exc), "code": "permission_denied"})

    @app.exception_handler(StoreLockedError)
    async def _lock_error_handler(_: Request, exc: StoreLockedError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"error": str(exc), "code": "store_locked"})

    @app.exception_handler(FileNotFoundError)
    async def _not_found_error_handler(_: Request, exc: FileNotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"error": str(exc), "code": "not_found"})

    def _get_owner() -> WorkspaceOwner:
        if state["owner"] is None:
            raise HTTPException(status_code=503, detail="Workspace owner not initialized.")
        return state["owner"]

    def _verify_mutation_origin(request: Request) -> None:
        sec_fetch_site = (request.headers.get("sec-fetch-site") or "").lower()
        if sec_fetch_site == "cross-site":
            raise HTTPException(status_code=403, detail="Cross-site mutation requests are forbidden.")

        origin = request.headers.get("origin")
        if origin and origin.rstrip("/") not in origins:
            raise HTTPException(status_code=403, detail=f"Untrusted origin '{origin}'.")

        required_token = api_token
        supplied_token = request.headers.get("x-reval-token")
        auth_header = request.headers.get("authorization") or ""
        if not supplied_token and auth_header.lower().startswith("bearer "):
            supplied_token = auth_header[7:].strip()

        if required_token:
            if supplied_token != required_token:
                raise HTTPException(status_code=401, detail="Invalid or missing API token.")
            return

        # For localhost Studio/CLI/MCP: require either matching internal server token or custom header (forces CORS preflight)
        client_tag = request.headers.get("x-reval-client")
        if supplied_token and state["server_token"] and supplied_token == state["server_token"]:
            return
        if client_tag in {"reval-studio", "reval-cli", "reval-mcp", "reval-test"}:
            return
        raise HTTPException(
            status_code=403,
            detail="Missing X-Reval-Client header or valid X-Reval-Token for mutation request.",
        )

    @app.get("/api/health")
    async def api_health() -> dict[str, Any]:
        own = _get_owner()
        data = await own.asubmit(lambda rv: rv.health().to_dict())
        data["activity_seq"] = own.sequence
        data["studio_available"] = studio_dir is not None
        return data

    @app.get("/api/graph")
    async def api_graph() -> dict[str, Any]:
        own = _get_owner()
        return await own.asubmit(lambda rv: rv.export_graph().to_dict())

    @app.get("/api/sources")
    async def api_sources() -> dict[str, Any]:
        own = _get_owner()
        items = await own.asubmit(lambda rv: rv.list_sources())
        return {"items": items}

    @app.get("/api/sources/{source_id}/revisions")
    async def api_source_revisions(source_id: str) -> dict[str, Any]:
        own = _get_owner()
        return await own.asubmit(lambda rv: rv.list_source_revisions(source_id))

    @app.get("/api/claims")
    async def api_claims(
        status: str | None = None,
        env: str | None = None,
        include_historical: bool = False,
    ) -> dict[str, Any]:
        own = _get_owner()
        items = await own.asubmit(
            lambda rv: rv.list_claims(status=status, environment=env, include_historical=include_historical)
        )
        return {"items": items}

    @app.get("/api/decisions")
    async def api_decisions() -> dict[str, Any]:
        own = _get_owner()
        items = await own.asubmit(lambda rv: rv.list_decisions())
        return {"items": items}

    @app.get("/api/repairs")
    async def api_repairs(status: str | None = "open") -> dict[str, Any]:
        own = _get_owner()
        items = await own.asubmit(lambda rv: rv.list_repairs(status=None if status == "all" else status))
        return {"items": items}

    @app.get("/api/events")
    async def api_events(limit: int = Query(default=50, ge=1, le=200), since_seq: int = 0) -> dict[str, Any]:
        own = _get_owner()
        graph_events = await own.asubmit(lambda rv: rv.list_events(limit=limit))
        live = own.recent_activity(since_seq=since_seq)
        return {
            "seq": live["seq"],
            "live_activity": live["items"],
            "graph_events": graph_events,
        }

    @app.get("/api/impact/{source_id}")
    async def api_impact(source_id: str) -> dict[str, Any]:
        own = _get_owner()
        return await own.asubmit(lambda rv: rv.analyze_impact(source_id).to_dict())

    @app.get("/api/inspect/{target_id}")
    async def api_inspect(target_id: str) -> dict[str, Any]:
        own = _get_owner()
        return await own.asubmit(lambda rv: rv.inspect(target_id))

    @app.get("/api/check/{target_id}")
    async def api_check(target_id: str) -> dict[str, Any]:
        own = _get_owner()
        return await own.asubmit(lambda rv: rv.check_context(target_id))

    @app.get("/api/retrieve")
    async def api_retrieve(
        q: str = Query(min_length=1),
        policy: RetrievalPolicy = RetrievalPolicy.STRICT,
        env: str | None = None,
        as_of: str | None = None,
        historical_mode: HistoricalMode = HistoricalMode.KNOWN_AT,
    ) -> dict[str, Any]:
        own = _get_owner()
        res = await own.asubmit(
            lambda rv: rv.retrieve(
                q,
                policy=policy,
                environment=env,
                as_of=as_of,
                historical_mode=historical_mode,
            ).to_dict()
        )
        return res

    @app.post("/api/sources/{source_id}/update", dependencies=[Depends(_verify_mutation_origin)])
    async def api_update_source(source_id: str, body: SourceUpdateBody) -> dict[str, Any]:
        own = _get_owner()
        res = await own.asubmit(
            lambda rv: rv.register_source(
                source_id=source_id,
                uri=body.uri,
                content=body.content,
                title=body.title,
            ).to_dict(),
            activity_note=f"Updated source '{source_id}'",
        )
        return res

    @app.post("/api/sources/sync", dependencies=[Depends(_verify_mutation_origin)])
    async def api_sync_sources() -> dict[str, Any]:
        own = _get_owner()
        root = Path(workspace_root or ".").resolve()
        results = await own.asubmit(
            lambda rv: [r.to_dict() for r in sync_workspace_sources(rv, workspace_root=root)],
            activity_note="Synchronized local workspace sources",
        )
        return {"results": results}

    @app.post("/api/claims", dependencies=[Depends(_verify_mutation_origin)])
    async def api_remember_claim(body: RememberClaimBody) -> dict[str, Any]:
        own = _get_owner()
        deps = [DependencySpec(d.target_id, d.semantics) for d in body.depends_on]
        return await own.asubmit(
            lambda rv: rv.remember(
                claim_id=body.claim_id,
                subject=body.subject,
                predicate=body.predicate,
                object_value=body.object_value,
                statement=body.statement,
                source_id=body.source_id,
                kind=body.kind,
                environment=body.environment,
                verification_policy=body.verification_policy,
                depends_on=deps,
                confidence=body.confidence,
                authority=body.authority,
                section_hint=body.section_hint,
                required_evidence=body.required_evidence,
            ),
            activity_note=f"Registered claim '{body.claim_id}'",
        )

    @app.post("/api/decisions", dependencies=[Depends(_verify_mutation_origin)])
    async def api_record_decision(body: RecordDecisionBody) -> dict[str, Any]:
        own = _get_owner()
        return await own.asubmit(
            lambda rv: rv.record_decision(
                decision_id=body.decision_id,
                summary=body.summary,
                used_claims=body.used_claims,
                execution_status=body.execution_status,
                owner=body.owner,
            ),
            activity_note=f"Recorded decision '{body.decision_id}'",
        )

    @app.post("/api/repairs/{claim_id}", dependencies=[Depends(_verify_mutation_origin)])
    async def api_repair_claim(claim_id: str, body: RepairClaimBody) -> dict[str, Any]:
        own = _get_owner()
        return await own.asubmit(
            lambda rv: rv.repair(
                claim_id=claim_id,
                new_statement=body.new_statement,
                new_object_value=body.new_object_value,
                source_id=body.source_id,
                new_claim_id=body.new_claim_id,
                resolution_note=body.resolution_note,
                actor=body.actor,
                confidence=body.confidence,
                authority=body.authority,
                section_hint=body.section_hint,
            ).to_dict(),
            activity_note=f"Repaired claim '{claim_id}'",
        )

    @app.post("/api/disputes/{winning_claim_id}/resolve", dependencies=[Depends(_verify_mutation_origin)])
    async def api_resolve_dispute(winning_claim_id: str, body: ResolveDisputeBody) -> dict[str, Any]:
        own = _get_owner()
        return await own.asubmit(
            lambda rv: rv.resolve_dispute(
                winning_claim_id=winning_claim_id,
                resolution_note=body.resolution_note,
                actor=body.actor,
                evidence_source_id=body.evidence_source_id,
                target_conflict_ids=body.target_conflict_ids,
            ).to_dict(),
            activity_note=f"Resolved dispute in favor of '{winning_claim_id}'",
        )

    @app.post("/api/decisions/{decision_id}/remediate", dependencies=[Depends(_verify_mutation_origin)])
    async def api_remediate_decision(decision_id: str, body: RemediateDecisionBody) -> dict[str, Any]:
        own = _get_owner()
        return await own.asubmit(
            lambda rv: rv.remediate_decision(
                decision_id=decision_id,
                actor=body.actor,
                remediation_note=body.remediation_note,
                action_taken=body.action_taken,
            ).to_dict(),
            activity_note=f"Remediated decision '{decision_id}'",
        )

    @app.post("/api/claims/{claim_id}/revalidate", dependencies=[Depends(_verify_mutation_origin)])
    async def api_revalidate_claim(claim_id: str, body: RevalidateClaimBody) -> dict[str, Any]:
        own = _get_owner()
        return await own.asubmit(
            lambda rv: rv.request_revalidation(
                claim_id,
                reason=body.reason,
                actor=body.actor,
            ),
            activity_note=f"Requested revalidation for '{claim_id}'",
        )

    @app.get("/api/assurance")
    async def api_assurance() -> dict[str, Any]:
        own = _get_owner()
        return await own.asubmit(lambda rv: rv.assurance().to_dict())

    @app.get("/api/repairs/{claim_id}/proposal")
    async def api_repair_proposal(
        request: Request,
        claim_id: str,
        use_ai: bool = False,
    ) -> dict[str, Any]:
        extractor = None
        if use_ai:
            _verify_mutation_origin(request)
            extractor = OpenAICompatibleExtractor.from_env()
            if extractor is None:
                raise ValueError(
                    "AI-assisted proposal requested, but REVAL_LLM_API_KEY and REVAL_LLM_MODEL are not configured."
                )
        own = _get_owner()
        return await own.asubmit(lambda rv: rv.propose_repair(claim_id, extractor=extractor))

    @app.get("/api/candidates")
    async def api_list_candidates(status: str | None = "pending") -> dict[str, Any]:
        own = _get_owner()
        norm_status = None if status == "all" else status
        items = await own.asubmit(lambda rv: rv.list_candidates(status=norm_status))
        return {"items": items}

    @app.post("/api/discover", dependencies=[Depends(_verify_mutation_origin)])
    async def api_discover(body: DiscoverBody) -> dict[str, Any]:
        extractor = None
        if body.use_ai:
            extractor = OpenAICompatibleExtractor.from_env()
            if extractor is None:
                raise ValueError(
                    "AI-assisted extraction requested, but REVAL_LLM_API_KEY and REVAL_LLM_MODEL are not configured."
                )
        own = _get_owner()
        root = Path(workspace_root or ".").resolve()
        return await own.asubmit(
            lambda rv: rv.discover(
                body.paths or None,
                workspace_root=root,
                preview=body.preview,
                from_sources=body.from_sources,
                extractor=extractor,
            ).to_dict(),
            activity_note=None if body.preview else "Discovered context candidates",
        )

    @app.post("/api/candidates/{candidate_id}", dependencies=[Depends(_verify_mutation_origin)])
    async def api_update_candidate(candidate_id: str, body: CandidateUpdateBody) -> dict[str, Any]:
        own = _get_owner()
        return await own.asubmit(
            lambda rv: rv.update_candidate(
                candidate_id,
                statement=body.statement,
                object_value=body.object_value,
                section_hint=body.section_hint,
                proposed_dependencies=body.proposed_dependencies,
            ),
            activity_note=f"Updated candidate '{candidate_id}'",
        )

    @app.post("/api/candidates/{candidate_id}/accept", dependencies=[Depends(_verify_mutation_origin)])
    async def api_accept_candidate(candidate_id: str, body: CandidateAcceptBody) -> dict[str, Any]:
        own = _get_owner()
        deps = (
            [DependencySpec(d.target_id, d.semantics) for d in body.approved_dependencies]
            if body.approved_dependencies is not None
            else None
        )
        return await own.asubmit(
            lambda rv: rv.accept_candidate(
                candidate_id,
                actor=body.actor,
                verification_policy=body.verification_policy,
                statement=body.statement,
                object_value=body.object_value,
                claim_id=body.claim_id,
                approve_dependencies=body.approve_dependencies,
                approved_dependencies=deps,
                required_evidence=body.required_evidence,
                as_unverified=body.as_unverified,
            ),
            activity_note=f"Accepted candidate '{candidate_id}'",
        )

    @app.post("/api/candidates/{candidate_id}/reject", dependencies=[Depends(_verify_mutation_origin)])
    async def api_reject_candidate(candidate_id: str, body: CandidateRejectBody) -> dict[str, Any]:
        own = _get_owner()
        return await own.asubmit(
            lambda rv: rv.reject_candidate(
                candidate_id,
                actor=body.actor,
                reason=body.reason,
            ),
            activity_note=f"Rejected candidate '{candidate_id}'",
        )

    @app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    async def api_catch_all(rest: str) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={"error": f"Unknown API endpoint '/api/{rest}'", "code": "not_found"},
        )

    if studio_dir is not None:
        assets_dir = studio_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="studio-assets")

        @app.get("/{full_path:path}", response_model=None)
        async def serve_studio_spa(full_path: str) -> FileResponse | JSONResponse:
            clean = full_path.lstrip("/")
            if clean:
                candidate = (studio_dir / clean).resolve()
                if candidate.is_relative_to(studio_dir.resolve()) and candidate.is_file():
                    return FileResponse(candidate)
                # Never fall back to index.html for missing files with extensions or /assets/ paths
                if "." in Path(clean).name or clean.startswith("assets/"):
                    return JSONResponse(
                        status_code=404,
                        content={"error": f"Static asset '{clean}' not found.", "code": "not_found"},
                    )
            return FileResponse(studio_dir / "index.html")
    else:
        @app.get("/{full_path:path}", response_class=HTMLResponse)
        async def studio_missing(full_path: str) -> HTMLResponse:  # noqa: ARG001
            return HTMLResponse(
                content=(
                    "<!doctype html><html lang='en'><body style='background:#0B1210;color:#F1FAF5;"
                    "font-family:system-ui;padding:2rem'><h1>Reval API Running</h1>"
                    "<p>Compiled Studio assets were not found. Query <code>/api/health</code> "
                    "or build <code>apps/studio</code> with <code>npm run build</code>.</p></body></html>"
                ),
                status_code=200,
            )

    return app
