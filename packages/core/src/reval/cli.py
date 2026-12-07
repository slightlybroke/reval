"""Command-line interface for Reval."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Callable

from reval.engine import Reval
from reval.graph import StoreLockedError
from reval.models import HistoricalMode, RetrievalPolicy
from reval.owner import RemoteWorkspaceClient, WorkspaceOwner, discover_active_server
from reval.seed import seed_demo_workspace

DEFAULT_DB = "data/reval.rl"
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, default=str))


def _add_common_flags(target: argparse.ArgumentParser, *, suppress_defaults: bool) -> None:
    db_default: Any = argparse.SUPPRESS if suppress_defaults else DEFAULT_DB
    ws_default: Any = argparse.SUPPRESS if suppress_defaults else "engineering"
    json_default: Any = argparse.SUPPRESS if suppress_defaults else False
    srv_default: Any = argparse.SUPPRESS if suppress_defaults else None
    std_default: Any = argparse.SUPPRESS if suppress_defaults else False
    tok_default: Any = argparse.SUPPRESS if suppress_defaults else None
    target.add_argument(
        "--db",
        default=db_default,
        help=f"Path to single-file Relate store (.rl). Default: {DEFAULT_DB}",
    )
    target.add_argument(
        "--workspace",
        default=ws_default,
        help="Workspace identifier inside the store. Default: engineering",
    )
    target.add_argument(
        "--server",
        default=srv_default,
        help="Optional running Reval server URL (auto-discovered by default when active).",
    )
    target.add_argument(
        "--standalone",
        action="store_true",
        default=std_default,
        help="Bypass running server discovery and open the .rl store directly.",
    )
    target.add_argument(
        "--api-token",
        default=tok_default,
        help="Bearer / X-Reval-Token for remote requests or server mutation protection.",
    )
    target.add_argument(
        "--json",
        action="store_true",
        default=json_default,
        dest="as_json",
        help="Emit machine-readable JSON output.",
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reval",
        description="Reval — The Context Integrity Platform built on Relate.",
    )
    _add_common_flags(parser, suppress_defaults=False)

    sub_common = argparse.ArgumentParser(add_help=False)
    _add_common_flags(sub_common, suppress_defaults=True)

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("health", parents=[sub_common], help="Show workspace context integrity summary.")

    p_inspect = sub.add_parser(
        "inspect", parents=[sub_common], help="Inspect provenance and dependencies for a claim or decision."
    )
    p_inspect.add_argument("target_id", help="Claim or Decision ID to inspect.")

    p_impact = sub.add_parser("impact", parents=[sub_common], help="Analyze downstream blast radius for a source.")
    p_impact.add_argument("source_id", help="Source ID to trace.")

    p_ret = sub.add_parser(
        "retrieve", parents=[sub_common], help="Retrieve matching context under an integrity policy."
    )
    p_ret.add_argument("query", help="Search query across claims.")
    p_ret.add_argument(
        "--policy",
        choices=[p.value for p in RetrievalPolicy],
        default=RetrievalPolicy.STRICT.value,
        help="Integrity policy to enforce. Default: strict",
    )
    p_ret.add_argument("--env", default=None, help="Optional environment scope filter.")
    p_ret.add_argument("--as-of", default=None, help="UTC ISO-8601 timestamp for historical policy.")
    p_ret.add_argument(
        "--historical-mode",
        choices=[m.value for m in HistoricalMode],
        default=HistoricalMode.KNOWN_AT.value,
        help="Historical semantics: known_at or applicable_at.",
    )

    p_src = sub.add_parser(
        "source-update", parents=[sub_common], help="Register or update a source and propagate impact."
    )
    p_src.add_argument("source_id", help="Source identifier.")
    p_src.add_argument("--uri", required=True, help="Source URI or file path.")
    p_src.add_argument("--content", required=True, help="Updated source text content.")
    p_src.add_argument("--title", default=None, help="Optional display title.")

    p_add = sub.add_parser(
        "source-add", parents=[sub_common], help="Ingest a local workspace file as a tracked source."
    )
    p_add.add_argument("source_id", help="Source identifier.")
    p_add.add_argument("file_path", help="Path to local file inside workspace root.")
    p_add.add_argument("--root", default=".", help="Workspace root directory. Default: .")
    p_add.add_argument("--title", default=None, help="Optional display title.")

    p_sync = sub.add_parser(
        "sync", parents=[sub_common], help="Synchronize registered workspace files against disk."
    )
    p_sync.add_argument("--root", default=".", help="Workspace root directory. Default: .")

    p_watch = sub.add_parser(
        "watch", parents=[sub_common], help="Watch local files and propagate revisions live via Sentinel."
    )
    p_watch.add_argument("paths", nargs="*", default=["."], help="Files or directories to watch.")
    p_watch.add_argument("--root", default=".", help="Workspace root directory. Default: .")
    p_watch.add_argument("--auto-register", action="store_true", help="Auto-register newly discovered files.")

    p_rep = sub.add_parser(
        "repair", parents=[sub_common], help="Preview or commit a verified repair superseding an affected claim."
    )
    p_rep.add_argument("claim_id", help="Existing claim ID to supersede.")
    p_rep.add_argument("--statement", default=None, help="Updated verified claim statement.")
    p_rep.add_argument("--object", default=None, dest="object_value", help="Updated structured object value.")
    p_rep.add_argument("--source", default=None, dest="source_id", help="Supporting source ID.")
    p_rep.add_argument("--note", default="", help="Resolution audit note.")
    p_rep.add_argument("--actor", default="cli-operator", help="Operator or agent actor.")
    p_rep.add_argument("--preview", action="store_true", help="Preview deterministic diff, proposal, and impact without writing.")
    p_rep.add_argument("--ai", action="store_true", help="Enable optional REVAL_LLM_* extractor proposal when previewing.")

    p_disc = sub.add_parser(
        "discover", parents=[sub_common], help="Acquire structured context candidates from docs/configs or existing revisions."
    )
    p_disc.add_argument("paths", nargs="*", help="Files or directories inside workspace root to scan.")
    p_disc.add_argument("--root", default=".", help="Workspace root directory. Default: .")
    p_disc.add_argument("--preview", action="store_true", help="Preview extracted candidates without writing to the store.")
    p_disc.add_argument("--from-sources", action="store_true", help="Discover candidates from registered SourceRevisions already in Relate.")
    p_disc.add_argument("--ai", action="store_true", help="Also run configured optional REVAL_LLM_* extractor.")

    p_cands = sub.add_parser(
        "candidates", parents=[sub_common], help="List discovered context candidates staged for review."
    )
    p_cands.add_argument(
        "--status",
        choices=["pending", "accepted", "rejected", "all"],
        default="pending",
        help="Filter candidate review status. Default: pending",
    )

    p_c_acc = sub.add_parser(
        "candidate-accept", parents=[sub_common], help="Accept a discovered candidate into the active context graph."
    )
    p_c_acc.add_argument("candidate_id", help="Candidate ID (e.g., cand_...).")
    p_c_acc.add_argument("--actor", default="cli-operator", help="Reviewer actor.")
    p_c_acc.add_argument("--statement", default=None, help="Optional edited claim statement.")
    p_c_acc.add_argument("--object", default=None, dest="object_value", help="Optional edited structured value.")
    p_c_acc.add_argument("--claim-id", default=None, help="Optional custom claim ID.")
    p_c_acc.add_argument("--approve-deps", action="store_true", help="Promote valid proposed dependencies onto the new claim.")
    p_c_acc.add_argument("--unverified", action="store_true", help="Register claim in unverified state pending extra evidence.")

    p_c_rej = sub.add_parser(
        "candidate-reject", parents=[sub_common], help="Reject a discovered candidate so repeated scans keep it suppressed."
    )
    p_c_rej.add_argument("candidate_id", help="Candidate ID (e.g., cand_...).")
    p_c_rej.add_argument("--actor", default="cli-operator", help="Reviewer actor.")
    p_c_rej.add_argument("--reason", default="Rejected during CLI review", help="Rejection rationale.")

    sub.add_parser(
        "assurance", parents=[sub_common], help="Run Reval Assurance structural coverage and gap diagnostics."
    )

    p_disp = sub.add_parser(
        "resolve-dispute", parents=[sub_common], help="Resolve contradictions with evidence and rationale."
    )
    p_disp.add_argument("winning_claim_id", help="Claim ID selected as winner.")
    p_disp.add_argument("--note", required=True, help="Evidence-backed resolution rationale.")
    p_disp.add_argument("--actor", required=True, help="Operator or agent resolving the dispute.")
    p_disp.add_argument("--evidence-source", default=None, help="Optional supporting source ID.")
    p_disp.add_argument("--conflict", action="append", default=None, help="Specific conflict claim ID(s) to resolve.")

    p_rem = sub.add_parser(
        "remediate", parents=[sub_common], help="Record explicit remediation for an executed decision."
    )
    p_rem.add_argument("decision_id", help="Decision ID to remediate.")
    p_rem.add_argument("--actor", required=True, help="Operator or agent performing remediation.")
    p_rem.add_argument("--note", required=True, help="Verification rationale.")
    p_rem.add_argument("--action", required=True, help="Concrete remediation action taken.")

    p_srv = sub.add_parser(
        "serve", parents=[sub_common], help="Start the single-owner FastAPI control plane and Studio UI."
    )
    p_srv.add_argument("--host", default="127.0.0.1", help="Bind host. Default: 127.0.0.1")
    p_srv.add_argument("--port", type=int, default=8787, help="Bind port. Default: 8787")
    p_srv.add_argument("--watch", action="append", default=None, help="Optional local path(s) to watch live.")
    p_srv.add_argument("--root", default=".", help="Workspace root directory for Sentinel. Default: .")
    p_srv.add_argument(
        "--allow-remote",
        action="store_true",
        help="Explicitly allow binding beyond loopback (requires --api-token or REVAL_API_TOKEN).",
    )

    p_mcp = sub.add_parser(
        "mcp", parents=[sub_common], help="Start the Reval MCP stdio server."
    )
    p_mcp.add_argument("--read-only", action="store_true", help="Disable all mutating MCP tools.")

    sub.add_parser("seed", parents=[sub_common], help="Create or reset the persistent sample workspace graph.")
    return parser


def _resolve_remote_client(args: argparse.Namespace, db_path: Path) -> RemoteWorkspaceClient | None:
    token = getattr(args, "api_token", None) or os.environ.get("REVAL_API_TOKEN")
    if args.server:
        return RemoteWorkspaceClient(args.server, token=token, client_name="reval-cli")
    if args.standalone or str(args.db) == ":memory:":
        return None
    meta = discover_active_server(db_path)
    if meta:
        return RemoteWorkspaceClient(
            meta["url"],
            token=token or meta.get("token"),
            client_name="reval-cli",
        )
    return None


def _run_local(
    db_path: Path,
    workspace_id: str,
    *,
    read_only: bool,
    fn: Callable[[Reval], Any],
) -> Any:
    with Reval.open(db_path, workspace_id=workspace_id, read_only=read_only) as rv:
        return fn(rv)


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    db_path = Path(args.db)

    if args.command == "seed":
        try:
            out_path = seed_demo_workspace(args.db)
        except StoreLockedError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(f"Seeded Reval workspace store at {out_path}")
        return 0

    if args.command == "serve":
        if args.host not in LOOPBACK_HOSTS and not args.allow_remote:
            print(
                f"Refusing to bind non-loopback host '{args.host}' without --allow-remote and an API token.",
                file=sys.stderr,
            )
            return 1
        token = args.api_token or os.environ.get("REVAL_API_TOKEN")
        if args.host not in LOOPBACK_HOSTS and not token:
            print(
                "Refusing remote bind without --api-token or REVAL_API_TOKEN configured.",
                file=sys.stderr,
            )
            return 1
        import uvicorn

        from reval.api import create_app

        app = create_app(
            db_path,
            workspace_id=args.workspace,
            watch_paths=args.watch,
            workspace_root=args.root,
            host=args.host,
            port=args.port,
            api_token=token,
        )
        uvicorn.run(app, host=args.host, port=args.port, workers=1, log_level="info")
        return 0

    if args.command == "mcp":
        from reval.mcp_server import run_mcp_stdio

        token = getattr(args, "api_token", None) or os.environ.get("REVAL_API_TOKEN")
        try:
            run_mcp_stdio(
                args.db,
                workspace_id=args.workspace,
                read_only=args.read_only,
                server_url=args.server,
                server_token=token,
                standalone=args.standalone,
            )
        except Exception as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        return 0

    if args.command == "watch":
        from reval.sentinel import SentinelWatcher

        with WorkspaceOwner(db_path, workspace_id=args.workspace) as owner:
            watcher = SentinelWatcher(
                owner,
                workspace_root=args.root,
                watch_paths=args.paths,
                auto_register=args.auto_register,
                on_results=lambda changes: print(
                    f"[Sentinel] Updated: {', '.join(c.source_id for c in changes)}",
                    flush=True,
                ),
            )
            print(f"Watching {', '.join(args.paths)} against {db_path} (Ctrl+C to stop)...")
            watcher.run_forever()
        return 0

    read_only = (
        args.command in {"health", "inspect", "impact", "retrieve", "assurance", "candidates"}
        or (args.command == "repair" and bool(args.preview))
        or (args.command == "discover" and bool(args.preview))
    )
    remote = _resolve_remote_client(args, db_path)
    missing_ro_db = (
        remote is None
        and read_only
        and str(args.db) != ":memory:"
        and not db_path.exists()
    )
    if missing_ro_db and not (args.command == "discover" and args.preview and not args.from_sources):
        print(f"Store not found at '{db_path}'. Run 'reval seed --db {db_path}' first.", file=sys.stderr)
        return 1

    try:
        if args.command == "health":
            data = (
                remote.health()
                if remote
                else _run_local(db_path, args.workspace, read_only=True, fn=lambda rv: rv.health().to_dict())
            )
            if args.as_json:
                _print_json(data)
            else:
                print(f"Workspace: {data['workspace_id']} ({data['database_path']})")
                print(f"Sources:   {data['total_sources']}")
                print(f"Claims:    {data['total_claims']} {data['status_counts']}")
                print(f"Repairs:   {data['open_repair_tasks']} open")
                print(
                    f"Decisions: {data['decisions_needing_review']}/{data['total_decisions']} need review "
                    f"({data.get('remediation_required_decisions', 0)} remediation_required)"
                )
            return 0

        if args.command == "inspect":
            data = (
                remote.inspect(args.target_id)
                if remote
                else _run_local(db_path, args.workspace, read_only=True, fn=lambda rv: rv.inspect(args.target_id))
            )
            _print_json(data)
            return 0

        if args.command == "impact":
            report = (
                remote.impact(args.source_id)
                if remote
                else _run_local(
                    db_path, args.workspace, read_only=True, fn=lambda rv: rv.analyze_impact(args.source_id).to_dict()
                )
            )
            if args.as_json:
                _print_json(report)
            else:
                print(f"Impact for source '{report['source_id']}' (active rev: {report['active_revision_id']})")
                print("Affected claims:")
                for item in report["affected_claims"]:
                    print(
                        f"  - {item['target_id']} [{item['target_status']}] ({item['disposition']}) path={' -> '.join(item['path_ids'])}"
                    )
                print("Affected decisions:")
                for item in report["flagged_decisions"]:
                    print(
                        f"  - {item['target_id']} [{item['target_status']}] ({item['disposition']}) path={' -> '.join(item['path_ids'])}"
                    )
                print("Unaffected references:")
                for item in report["unaffected_references"]:
                    print(
                        f"  - {item['target_id']} [{item['target_status']}] ({item['disposition']}) path={' -> '.join(item['path_ids'])}"
                    )
            return 0

        if args.command == "retrieve":
            res = (
                remote.retrieve(
                    args.query,
                    policy=args.policy,
                    environment=args.env,
                    as_of=args.as_of,
                    historical_mode=args.historical_mode,
                )
                if remote
                else _run_local(
                    db_path,
                    args.workspace,
                    read_only=True,
                    fn=lambda rv: rv.retrieve(
                        args.query,
                        policy=args.policy,
                        environment=args.env,
                        as_of=args.as_of,
                        historical_mode=args.historical_mode,
                    ).to_dict(),
                )
            )
            if args.as_json:
                _print_json(res)
            else:
                extra = f" | as_of={res['as_of']} ({res['historical_mode']})" if res.get("as_of") else ""
                print(f"Query: '{res['query']}' | Policy: {res['policy']}{extra}")
                print(f"Returned ({len(res['items'])}):")
                for item in res["items"]:
                    warn = f" [WARNING: {item['warning']}]" if item.get("warning") else ""
                    print(f"  + {item['claim_id']} [{item['status']}] {item['statement']}{warn}")
                print(f"Blocked ({len(res['blocked'])}):")
                for b in res["blocked"]:
                    print(f"  x {b['claim_id']} [{b['status']}] {b['reason']}")
            return 0

        if args.command == "source-update":
            res = (
                remote.register_source(args.source_id, args.uri, args.content, title=args.title)
                if remote
                else _run_local(
                    db_path,
                    args.workspace,
                    read_only=False,
                    fn=lambda rv: rv.register_source(
                        source_id=args.source_id,
                        uri=args.uri,
                        content=args.content,
                        title=args.title,
                    ).to_dict(),
                )
            )
            _print_json(res)
            return 0

        if args.command == "source-add":
            from reval.sentinel import prepare_workspace_file, sync_file

            if remote:
                resolved, uri, content = prepare_workspace_file(args.file_path, args.root)
                res = remote.register_source(
                    args.source_id,
                    uri,
                    content,
                    title=args.title or resolved.name,
                )
            else:
                res = _run_local(
                    db_path,
                    args.workspace,
                    read_only=False,
                    fn=lambda rv: sync_file(
                        rv,
                        source_id=args.source_id,
                        file_path=args.file_path,
                        workspace_root=args.root,
                        title=args.title,
                    ).to_dict(),
                )
            _print_json(res)
            return 0

        if args.command == "sync":
            from reval.sentinel import sync_workspace_sources

            res = (
                remote.request("POST", "/api/sources/sync", json_body={})
                if remote
                else {
                    "results": _run_local(
                        db_path,
                        args.workspace,
                        read_only=False,
                        fn=lambda rv: [r.to_dict() for r in sync_workspace_sources(rv, workspace_root=args.root)],
                    )
                }
            )
            _print_json(res)
            return 0

        if args.command == "discover":
            from reval.discovery import OpenAICompatibleExtractor

            extractor = None
            if args.ai:
                extractor = OpenAICompatibleExtractor.from_env()
                if extractor is None:
                    raise ValueError(
                        "AI-assisted discovery requires REVAL_LLM_API_KEY and REVAL_LLM_MODEL environment variables."
                    )

            if remote:
                res = remote.discover(
                    {
                        "paths": args.paths,
                        "preview": bool(args.preview),
                        "from_sources": bool(args.from_sources),
                        "use_ai": bool(args.ai),
                    }
                )
            else:
                target_db: str | Path = ":memory:" if (args.preview and not db_path.exists()) else db_path
                ro_mode = bool(args.preview) and str(target_db) != ":memory:"
                res = _run_local(
                    target_db,
                    args.workspace,
                    read_only=ro_mode,
                    fn=lambda rv: rv.discover(
                        args.paths or None,
                        workspace_root=args.root,
                        preview=bool(args.preview),
                        from_sources=bool(args.from_sources),
                        extractor=extractor,
                    ).to_dict(),
                )
            if args.as_json:
                _print_json(res)
            else:
                mode_label = "preview" if res["preview"] else "staged"
                print(
                    f"Reval Discover ({mode_label}): scanned {res['sources_scanned']} source(s), "
                    f"found {len(res['candidates'])} candidate(s) "
                    f"({res['new_candidates']} new, {res['existing_candidates']} existing; skipped {res['files_skipped']})"
                )
                for c in res["candidates"][:25]:
                    deps_n = len(c.get("proposed_dependencies") or [])
                    sec = f" [{c['section_hint']}]" if c.get("section_hint") else ""
                    print(
                        f"  - {c['candidate_id']} [{c['status']}] ({c['extraction_method']}){sec} "
                        f"{c['source_id']}: {c['statement']} (deps={deps_n})"
                    )
                if len(res["candidates"]) > 25:
                    print(f"  ... ({len(res['candidates']) - 25} more; pass --json to view all)")
                for lim in res.get("limitations") or []:
                    print(f"Note: {lim}")
            return 0

        if args.command == "candidates":
            norm_status = None if args.status == "all" else args.status
            res = (
                remote.candidates(status=args.status)
                if remote
                else {
                    "items": _run_local(
                        db_path,
                        args.workspace,
                        read_only=True,
                        fn=lambda rv: rv.list_candidates(status=norm_status),
                    )
                }
            )
            _print_json(res)
            return 0

        if args.command == "candidate-accept":
            payload = {
                "actor": args.actor,
                "statement": args.statement,
                "object_value": args.object_value,
                "claim_id": args.claim_id,
                "approve_dependencies": bool(args.approve_deps),
                "as_unverified": bool(args.unverified),
            }
            res = (
                remote.accept_candidate(args.candidate_id, payload)
                if remote
                else _run_local(
                    db_path,
                    args.workspace,
                    read_only=False,
                    fn=lambda rv: rv.accept_candidate(
                        args.candidate_id,
                        actor=args.actor,
                        statement=args.statement,
                        object_value=args.object_value,
                        claim_id=args.claim_id,
                        approve_dependencies=bool(args.approve_deps),
                        as_unverified=bool(args.unverified),
                    ),
                )
            )
            _print_json(res)
            return 0

        if args.command == "candidate-reject":
            payload = {"actor": args.actor, "reason": args.reason}
            res = (
                remote.reject_candidate(args.candidate_id, payload)
                if remote
                else _run_local(
                    db_path,
                    args.workspace,
                    read_only=False,
                    fn=lambda rv: rv.reject_candidate(
                        args.candidate_id,
                        actor=args.actor,
                        reason=args.reason,
                    ),
                )
            )
            _print_json(res)
            return 0

        if args.command == "assurance":
            res = (
                remote.assurance()
                if remote
                else _run_local(db_path, args.workspace, read_only=True, fn=lambda rv: rv.assurance().to_dict())
            )
            if args.as_json:
                _print_json(res)
            else:
                metrics = res["observed_metrics"]
                print(
                    f"Reval Assurance ({res['workspace_id']}): "
                    f"{metrics['total_gaps']} gap(s) ({metrics['high_severity_gaps']} high) across "
                    f"{metrics['active_claims']} active claim(s), {metrics['total_sources']} source(s), "
                    f"{metrics['total_decisions']} decision(s)"
                )
                for g in res["gaps"]:
                    print(f"  - [{g['severity'].upper()}] ({g['category']}) {g['target_id']}: {g['explanation']}")
                print(f"Disclosure: {res['completeness_warning']}")
            return 0

        if args.command == "repair":
            if args.preview:
                from reval.discovery import OpenAICompatibleExtractor

                extractor = None
                if args.ai:
                    extractor = OpenAICompatibleExtractor.from_env()
                    if extractor is None:
                        raise ValueError(
                            "AI-assisted proposal requires REVAL_LLM_API_KEY and REVAL_LLM_MODEL environment variables."
                        )
                res = (
                    remote.propose_repair(args.claim_id, use_ai=bool(args.ai))
                    if remote
                    else _run_local(
                        db_path,
                        args.workspace,
                        read_only=True,
                        fn=lambda rv: rv.propose_repair(args.claim_id, extractor=extractor),
                    )
                )
                _print_json(res)
                return 0

            if not args.statement or not args.object_value or not args.source_id:
                raise ValueError("--statement, --object, and --source are required unless --preview is specified.")

            payload = {
                "new_statement": args.statement,
                "new_object_value": args.object_value,
                "source_id": args.source_id,
                "resolution_note": args.note,
                "actor": args.actor,
            }
            res = (
                remote.repair(args.claim_id, payload)
                if remote
                else _run_local(
                    db_path,
                    args.workspace,
                    read_only=False,
                    fn=lambda rv: rv.repair(
                        claim_id=args.claim_id,
                        new_statement=args.statement,
                        new_object_value=args.object_value,
                        source_id=args.source_id,
                        resolution_note=args.note,
                        actor=args.actor,
                    ).to_dict(),
                )
            )
            _print_json(res)
            return 0

        if args.command == "resolve-dispute":
            payload = {
                "resolution_note": args.note,
                "actor": args.actor,
                "evidence_source_id": args.evidence_source,
                "target_conflict_ids": args.conflict,
            }
            res = (
                remote.resolve_dispute(args.winning_claim_id, payload)
                if remote
                else _run_local(
                    db_path,
                    args.workspace,
                    read_only=False,
                    fn=lambda rv: rv.resolve_dispute(
                        winning_claim_id=args.winning_claim_id,
                        resolution_note=args.note,
                        actor=args.actor,
                        evidence_source_id=args.evidence_source,
                        target_conflict_ids=args.conflict,
                    ).to_dict(),
                )
            )
            _print_json(res)
            return 0

        if args.command == "remediate":
            payload = {
                "actor": args.actor,
                "remediation_note": args.note,
                "action_taken": args.action,
            }
            res = (
                remote.remediate_decision(args.decision_id, payload)
                if remote
                else _run_local(
                    db_path,
                    args.workspace,
                    read_only=False,
                    fn=lambda rv: rv.remediate_decision(
                        decision_id=args.decision_id,
                        actor=args.actor,
                        remediation_note=args.note,
                        action_taken=args.action,
                    ).to_dict(),
                )
            )
            _print_json(res)
            return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
