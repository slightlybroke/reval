"""Reval MCP stdio server supporting standalone, server-connected, and read-only modes."""

from __future__ import annotations

import logging
import os
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from reval.models import (
    AuthorityLevel,
    DecisionStatus,
    DependencySemantics,
    DependencySpec,
    HistoricalMode,
    RetrievalPolicy,
)
from reval.owner import RemoteWorkspaceClient, WorkspaceOwner, discover_active_server


def _configure_stderr_logging() -> None:
    """Keep stdout strictly reserved for JSON-RPC MCP frames."""
    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
    stderr_handler = logging.StreamHandler(sys.stderr)
    stderr_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
    root.addHandler(stderr_handler)
    root.setLevel(logging.WARNING)


class _MCPBridge:
    """Routes tool calls either to an owning WorkspaceOwner or an active Reval HTTP server."""

    def __init__(
        self,
        database: str | Path,
        *,
        workspace_id: str = "engineering",
        read_only: bool = False,
        server_url: str | None = None,
        server_token: str | None = None,
        standalone: bool = False,
    ) -> None:
        self.database = str(database)
        self.workspace_id = workspace_id
        self.read_only = read_only
        self.remote: RemoteWorkspaceClient | None = None
        self.owner: WorkspaceOwner | None = None

        if server_url:
            tok = server_token or os.environ.get("REVAL_API_TOKEN")
            self.remote = RemoteWorkspaceClient(server_url, token=tok, client_name="reval-mcp")
            return

        if not standalone and self.database != ":memory:":
            discovered = discover_active_server(self.database)
            if discovered:
                tok = server_token or os.environ.get("REVAL_API_TOKEN") or discovered.get("token")
                self.remote = RemoteWorkspaceClient(
                    discovered["url"],
                    token=tok,
                    client_name="reval-mcp",
                )
                return

        if read_only and self.database != ":memory:" and not Path(self.database).exists():
            raise FileNotFoundError(
                f"Store not found at '{self.database}' for read-only MCP session."
            )

        self.owner = WorkspaceOwner(self.database, workspace_id=workspace_id, read_only=read_only)

    def require_writable(self, tool_name: str) -> None:
        if self.read_only:
            raise PermissionError(
                f"Tool '{tool_name}' is blocked because the Reval MCP server is running in read-only mode."
            )

    def call(self, local_fn: Any, remote_fn: Any) -> Any:
        if self.remote is not None:
            return remote_fn(self.remote)
        assert self.owner is not None
        return self.owner.submit(local_fn)

    def close(self) -> None:
        if self.owner is not None:
            self.owner.close()
            self.owner = None


def create_mcp_server(
    database: str | Path = "data/reval.rl",
    *,
    workspace_id: str = "engineering",
    read_only: bool = False,
    server_url: str | None = None,
    server_token: str | None = None,
    standalone: bool = False,
) -> tuple[MCPServer, _MCPBridge]:
    """Create a configured MCPServer exposing Reval's context-integrity tools."""
    _configure_stderr_logging()
    bridge = _MCPBridge(
        database,
        workspace_id=workspace_id,
        read_only=read_only,
        server_url=server_url,
        server_token=server_token,
        standalone=standalone,
    )

    server = MCPServer(
        name="reval",
        title="Reval Context Integrity Platform",
        description="Dependency-aware context integrity tools backed by Relate.",
        log_level="WARNING",
    )

    ro_hints = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True)
    write_hints = ToolAnnotations(readOnlyHint=False, destructiveHint=False)

    @server.tool(
        name="context_health",
        description="Inspect workspace source, claim, repair task, and decision integrity counts.",
        annotations=ro_hints,
    )
    def context_health() -> dict[str, Any]:
        return bridge.call(
            lambda rv: rv.health().to_dict(),
            lambda rc: rc.health(),
        )

    @server.tool(
        name="retrieve_context",
        description="Retrieve policy-gated context claims (strict, advisory, or historical with as_of).",
        annotations=ro_hints,
    )
    def retrieve_context(
        query: str,
        policy: str = RetrievalPolicy.STRICT.value,
        environment: str | None = None,
        as_of: str | None = None,
        historical_mode: str = HistoricalMode.KNOWN_AT.value,
    ) -> dict[str, Any]:
        return bridge.call(
            lambda rv: rv.retrieve(
                query,
                policy=policy,
                environment=environment,
                as_of=as_of,
                historical_mode=historical_mode,
            ).to_dict(),
            lambda rc: rc.retrieve(
                query,
                policy=policy,
                environment=environment,
                as_of=as_of,
                historical_mode=historical_mode,
            ),
        )

    @server.tool(
        name="inspect_context",
        description="Inspect provenance, evidence revisions, dependency links, transitions, and tasks for a claim or decision.",
        annotations=ro_hints,
    )
    def inspect_context(target_id: str) -> dict[str, Any]:
        return bridge.call(
            lambda rv: rv.inspect(target_id),
            lambda rc: rc.inspect(target_id),
        )

    @server.tool(
        name="check_context",
        description="Assess strict-policy eligibility, current evidence, and open conflicts for a claim or decision.",
        annotations=ro_hints,
    )
    def check_context(target_id: str) -> dict[str, Any]:
        return bridge.call(
            lambda rv: rv.check_context(target_id),
            lambda rc: rc.check_context(target_id),
        )

    @server.tool(
        name="analyze_impact",
        description="Trace downstream blast-radius paths from a source across claims and decisions.",
        annotations=ro_hints,
    )
    def analyze_impact(source_id: str) -> dict[str, Any]:
        return bridge.call(
            lambda rv: rv.analyze_impact(source_id).to_dict(),
            lambda rc: rc.impact(source_id),
        )

    @server.tool(
        name="remember_context",
        description="Register a structured claim linked to an active source revision and optional typed dependencies.",
        annotations=write_hints,
    )
    def remember_context(
        claim_id: str,
        subject: str,
        predicate: str,
        object_value: str,
        statement: str,
        source_id: str,
        environment: str = "production",
        depends_on: list[dict[str, str]] | None = None,
        authority: str = AuthorityLevel.SECONDARY.value,
        confidence: float | None = None,
        section_hint: str | None = None,
    ) -> dict[str, Any]:
        bridge.require_writable("remember_context")
        dep_specs = [
            DependencySpec(d["target_id"], DependencySemantics(d.get("semantics", "requires")))
            for d in (depends_on or [])
        ]
        return bridge.call(
            lambda rv: rv.remember(
                claim_id=claim_id,
                subject=subject,
                predicate=predicate,
                object_value=object_value,
                statement=statement,
                source_id=source_id,
                environment=environment,
                depends_on=dep_specs,
                authority=authority,
                confidence=confidence,
                section_hint=section_hint,
            ),
            lambda rc: rc.remember(
                {
                    "claim_id": claim_id,
                    "subject": subject,
                    "predicate": predicate,
                    "object_value": object_value,
                    "statement": statement,
                    "source_id": source_id,
                    "environment": environment,
                    "depends_on": depends_on or [],
                    "authority": authority,
                    "confidence": confidence,
                    "section_hint": section_hint,
                }
            ),
        )

    @server.tool(
        name="record_decision",
        description="Record an agent decision (proposed, pending, or executed) linked to the claims it relied upon.",
        annotations=write_hints,
    )
    def record_decision(
        decision_id: str,
        summary: str,
        used_claims: list[str],
        execution_status: str = DecisionStatus.PROPOSED.value,
        owner: str = "mcp-agent",
    ) -> dict[str, Any]:
        bridge.require_writable("record_decision")
        return bridge.call(
            lambda rv: rv.record_decision(
                decision_id=decision_id,
                summary=summary,
                used_claims=used_claims,
                execution_status=execution_status,
                owner=owner,
            ),
            lambda rc: rc.record_decision(
                {
                    "decision_id": decision_id,
                    "summary": summary,
                    "used_claims": used_claims,
                    "execution_status": execution_status,
                    "owner": owner,
                }
            ),
        )

    @server.tool(
        name="report_change",
        description="Register a new source content revision and propagate dependency-aware invalidation.",
        annotations=write_hints,
    )
    def report_change(
        source_id: str,
        uri: str,
        content: str,
        title: str | None = None,
    ) -> dict[str, Any]:
        bridge.require_writable("report_change")
        return bridge.call(
            lambda rv: rv.register_source(source_id=source_id, uri=uri, content=content, title=title).to_dict(),
            lambda rc: rc.register_source(source_id, uri, content, title=title),
        )

    @server.tool(
        name="request_revalidation",
        description="Flag a claim as revalidating and open a tracked RepairTask.",
        annotations=write_hints,
    )
    def request_revalidation(
        claim_id: str,
        reason: str = "Manual revalidation requested",
        actor: str = "mcp-agent",
    ) -> dict[str, Any]:
        bridge.require_writable("request_revalidation")
        return bridge.call(
            lambda rv: rv.request_revalidation(claim_id, reason=reason, actor=actor),
            lambda rc: rc.request_revalidation(claim_id, {"reason": reason, "actor": actor}),
        )

    @server.tool(
        name="repair_context",
        description="Supersede a stale claim with a verified replacement linked to current evidence.",
        annotations=write_hints,
    )
    def repair_context(
        claim_id: str,
        new_statement: str,
        new_object_value: str,
        source_id: str,
        resolution_note: str = "",
        actor: str = "mcp-agent",
    ) -> dict[str, Any]:
        bridge.require_writable("repair_context")
        return bridge.call(
            lambda rv: rv.repair(
                claim_id=claim_id,
                new_statement=new_statement,
                new_object_value=new_object_value,
                source_id=source_id,
                resolution_note=resolution_note,
                actor=actor,
            ).to_dict(),
            lambda rc: rc.repair(
                claim_id,
                {
                    "new_statement": new_statement,
                    "new_object_value": new_object_value,
                    "source_id": source_id,
                    "resolution_note": resolution_note,
                    "actor": actor,
                },
            ),
        )

    @server.tool(
        name="resolve_dispute",
        description="Resolve specific conflicts on a disputed claim with explicit rationale, actor, and evidence.",
        annotations=write_hints,
    )
    def resolve_dispute(
        winning_claim_id: str,
        resolution_note: str,
        actor: str = "mcp-agent",
        evidence_source_id: str | None = None,
        target_conflict_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        bridge.require_writable("resolve_dispute")
        return bridge.call(
            lambda rv: rv.resolve_dispute(
                winning_claim_id=winning_claim_id,
                resolution_note=resolution_note,
                actor=actor,
                evidence_source_id=evidence_source_id,
                target_conflict_ids=target_conflict_ids,
            ).to_dict(),
            lambda rc: rc.resolve_dispute(
                winning_claim_id,
                {
                    "resolution_note": resolution_note,
                    "actor": actor,
                    "evidence_source_id": evidence_source_id,
                    "target_conflict_ids": target_conflict_ids,
                },
            ),
        )

    @server.tool(
        name="remediate_decision",
        description="Explicitly record remediation for an executed or flagged decision.",
        annotations=write_hints,
    )
    def remediate_decision(
        decision_id: str,
        actor: str,
        remediation_note: str,
        action_taken: str,
    ) -> dict[str, Any]:
        bridge.require_writable("remediate_decision")
        return bridge.call(
            lambda rv: rv.remediate_decision(
                decision_id=decision_id,
                actor=actor,
                remediation_note=remediation_note,
                action_taken=action_taken,
            ).to_dict(),
            lambda rc: rc.remediate_decision(
                decision_id,
                {
                    "actor": actor,
                    "remediation_note": remediation_note,
                    "action_taken": action_taken,
                },
            ),
        )

    @server.tool(
        name="coverage_assurance",
        description="Run Reval Assurance structural coverage diagnostics exposing gaps, unanchored sources, orphaned claims, and pending candidates.",
        annotations=ro_hints,
    )
    def coverage_assurance() -> dict[str, Any]:
        return bridge.call(
            lambda rv: rv.assurance().to_dict(),
            lambda rc: rc.assurance(),
        )

    @server.tool(
        name="list_candidates",
        description="List discovered context candidates awaiting human/policy review (pending, accepted, rejected, or all).",
        annotations=ro_hints,
    )
    def list_candidates(status: str = "pending") -> dict[str, Any]:
        norm_status = None if status == "all" else status
        return bridge.call(
            lambda rv: {"items": rv.list_candidates(status=norm_status)},
            lambda rc: rc.candidates(status=status),
        )

    @server.tool(
        name="preview_repair",
        description="Generate a non-binding repair preview showing revision diff, candidate suggestion, and downstream claim/decision impact.",
        annotations=ro_hints,
    )
    def preview_repair(claim_id: str) -> dict[str, Any]:
        return bridge.call(
            lambda rv: rv.propose_repair(claim_id),
            lambda rc: rc.propose_repair(claim_id),
        )

    return server, bridge


@contextmanager
def mcp_session(
    database: str | Path = "data/reval.rl",
    *,
    workspace_id: str = "engineering",
    read_only: bool = False,
    server_url: str | None = None,
    server_token: str | None = None,
    standalone: bool = False,
) -> Iterator[MCPServer]:
    server, bridge = create_mcp_server(
        database,
        workspace_id=workspace_id,
        read_only=read_only,
        server_url=server_url,
        server_token=server_token,
        standalone=standalone,
    )
    try:
        yield server
    finally:
        bridge.close()


def run_mcp_stdio(
    database: str | Path = "data/reval.rl",
    *,
    workspace_id: str = "engineering",
    read_only: bool = False,
    server_url: str | None = None,
    server_token: str | None = None,
    standalone: bool = False,
) -> None:
    """Run the Reval MCP server over stdio until EOF."""
    with mcp_session(
        database,
        workspace_id=workspace_id,
        read_only=read_only,
        server_url=server_url,
        server_token=server_token,
        standalone=standalone,
    ) as server:
        server.run(transport="stdio")
