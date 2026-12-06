"""Command-line interface for Reval."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from reval.engine import Reval
from reval.models import RetrievalPolicy
from reval.seed import seed_demo_workspace

DEFAULT_DB = "data/reval.rl"


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, default=str))


def _add_common_flags(target: argparse.ArgumentParser, *, suppress_defaults: bool) -> None:
    db_default: Any = argparse.SUPPRESS if suppress_defaults else DEFAULT_DB
    ws_default: Any = argparse.SUPPRESS if suppress_defaults else "engineering"
    json_default: Any = argparse.SUPPRESS if suppress_defaults else False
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

    p_src = sub.add_parser(
        "source-update", parents=[sub_common], help="Register or update a source and propagate impact."
    )
    p_src.add_argument("source_id", help="Source identifier.")
    p_src.add_argument("--uri", required=True, help="Source URI or file path.")
    p_src.add_argument("--content", required=True, help="Updated source text content.")
    p_src.add_argument("--title", default=None, help="Optional display title.")

    p_rep = sub.add_parser(
        "repair", parents=[sub_common], help="Repair a stale or disputed claim with a verified revision."
    )
    p_rep.add_argument("claim_id", help="Existing claim ID to supersede.")
    p_rep.add_argument("--statement", required=True, help="Updated verified claim statement.")
    p_rep.add_argument("--object", required=True, dest="object_value", help="Updated structured object value.")
    p_rep.add_argument("--source", required=True, dest="source_id", help="Supporting source ID.")
    p_rep.add_argument("--note", default="", help="Resolution audit note.")

    sub.add_parser("seed", parents=[sub_common], help="Create or reset the persistent sample workspace graph.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "seed":
        out_path = seed_demo_workspace(args.db)
        print(f"Seeded Reval workspace store at {out_path}")
        return 0

    db_path = Path(args.db)
    read_only = args.command in {"health", "inspect", "impact", "retrieve"}
    if read_only and not db_path.exists():
        print(f"Store not found at '{db_path}'. Run 'reval seed --db {db_path}' first.", file=sys.stderr)
        return 1

    try:
        with Reval.open(db_path, workspace_id=args.workspace, read_only=read_only) as rv:
            if args.command == "health":
                data = rv.health().to_dict()
                if args.as_json:
                    _print_json(data)
                else:
                    print(f"Workspace: {data['workspace_id']} ({data['database_path']})")
                    print(f"Sources:   {data['total_sources']}")
                    print(f"Claims:    {data['total_claims']} {data['status_counts']}")
                    print(f"Repairs:   {data['open_repair_tasks']} open")
                    print(
                        f"Decisions: {data['decisions_needing_review']}/{data['total_decisions']} need review"
                    )
                return 0

            if args.command == "inspect":
                _print_json(rv.inspect(args.target_id))
                return 0

            if args.command == "impact":
                report = rv.analyze_impact(args.source_id).to_dict()
                if args.as_json:
                    _print_json(report)
                else:
                    print(f"Impact for source '{report['source_id']}' (active rev: {report['active_revision_id']})")
                    print("Affected claims:")
                    for item in report["affected_claims"]:
                        print(f"  - {item['target_id']} [{item['target_status']}] ({item['disposition']}) path={' -> '.join(item['path_ids'])}")
                    print("Affected decisions:")
                    for item in report["flagged_decisions"]:
                        print(f"  - {item['target_id']} [{item['target_status']}] ({item['disposition']}) path={' -> '.join(item['path_ids'])}")
                    print("Unaffected references:")
                    for item in report["unaffected_references"]:
                        print(f"  - {item['target_id']} [{item['target_status']}] ({item['disposition']}) path={' -> '.join(item['path_ids'])}")
                return 0

            if args.command == "retrieve":
                res = rv.retrieve(args.query, policy=args.policy, environment=args.env).to_dict()
                if args.as_json:
                    _print_json(res)
                else:
                    print(f"Query: '{res['query']}' | Policy: {res['policy']}")
                    print(f"Returned ({len(res['items'])}):")
                    for item in res["items"]:
                        warn = f" [WARNING: {item['warning']}]" if item["warning"] else ""
                        print(f"  + {item['claim_id']} [{item['status']}] {item['statement']}{warn}")
                    print(f"Blocked ({len(res['blocked'])}):")
                    for b in res["blocked"]:
                        print(f"  x {b['claim_id']} [{b['status']}] {b['reason']}")
                return 0

            if args.command == "source-update":
                res = rv.register_source(
                    source_id=args.source_id,
                    uri=args.uri,
                    content=args.content,
                    title=args.title,
                ).to_dict()
                _print_json(res)
                return 0

            if args.command == "repair":
                res = rv.repair(
                    claim_id=args.claim_id,
                    new_statement=args.statement,
                    new_object_value=args.object_value,
                    source_id=args.source_id,
                    resolution_note=args.note,
                ).to_dict()
                _print_json(res)
                return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
