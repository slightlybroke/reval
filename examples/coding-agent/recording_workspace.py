"""Reproducible, isolated, persistent live recording workspace for Reval demos.

Creates or resets a standalone Relate single-file store (default:
`.reval/recording-workspace/recording.rl`) populated strictly in a verified
pre-drift state with real local source files on disk so every CLI and Studio
step in a live demo targets the same persistent workspace without altering
the canonical seeded store (`data/reval.rl`).
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path
from typing import Any

from reval import (
    AuthorityLevel,
    DecisionStatus,
    DependencySemantics,
    DependencySpec,
    RetrievalPolicy,
    Reval,
)
from reval.sentinel import sync_file

DEFAULT_WORKSPACE_DIR = Path(".reval/recording-workspace")
RECORDING_WORKSPACE_ID = "recording-demo"

AUTH_DOC_INITIAL = """# Authentication Specification

## Signing
Gateway API signs and validates internal JWT bearer tokens using HS256 shared secrets.

## Session Notes
Standard short-lived access tokens expire after 15 minutes.
"""

GATEWAY_YAML_INITIAL = """validator_mode: hs256_shared_secret
jwks_enabled: false
"""

GUIDE_MD_INITIAL = """# Developer Onboarding Guide

See [Authentication Specification](auth.md) for API token background before onboarding.
"""


def init_recording_workspace(
    workspace_dir: str | Path = DEFAULT_WORKSPACE_DIR,
    *,
    reset: bool = False,
) -> dict[str, Any]:
    """Initialize (or cleanly reset) the persistent pre-drift recording workspace."""
    root = Path(workspace_dir).resolve()
    if reset and root.exists():
        shutil.rmtree(root)

    docs_dir = root / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    db_path = root / "recording.rl"
    if not reset and db_path.exists():
        raise FileExistsError(
            f"Recording store already exists at '{db_path}'. Pass --reset to recreate a clean pre-drift state."
        )

    auth_md = docs_dir / "auth.md"
    gateway_yaml = docs_dir / "gateway.yaml"
    guide_md = docs_dir / "guide.md"

    auth_md.write_text(AUTH_DOC_INITIAL, encoding="utf-8")
    gateway_yaml.write_text(GATEWAY_YAML_INITIAL, encoding="utf-8")
    guide_md.write_text(GUIDE_MD_INITIAL, encoding="utf-8")

    with Reval.open(db_path, workspace_id=RECORDING_WORKSPACE_ID) as rv:
        sync_file(rv, source_id="auth-spec", file_path=auth_md, workspace_root=root, title="Authentication Spec")
        sync_file(rv, source_id="gateway-cfg", file_path=gateway_yaml, workspace_root=root, title="Gateway Config")
        sync_file(rv, source_id="dev-guide", file_path=guide_md, workspace_root=root, title="Developer Guide")

        rv.remember(
            claim_id="ctx_jwt_alg",
            subject="auth",
            predicate="signing_alg",
            object_value="HS256",
            statement="Authentication signs JWTs using HS256 shared secrets.",
            source_id="auth-spec",
            section_hint="Signing",
            authority=AuthorityLevel.AUTHORITATIVE,
            confidence=0.88,
        )
        rv.remember(
            claim_id="ctx_session_ttl",
            subject="auth",
            predicate="session_ttl",
            object_value="15m",
            statement="Access tokens expire after 15 minutes.",
            source_id="auth-spec",
            section_hint="Session Notes",
            authority=AuthorityLevel.AUTHORITATIVE,
            confidence=0.85,
        )
        rv.remember(
            claim_id="ctx_gateway_mw",
            subject="api_gateway",
            predicate="middleware",
            object_value="hs256_validator",
            statement="Gateway middleware validates bearer tokens using the HS256 shared secret.",
            source_id="gateway-cfg",
            authority=AuthorityLevel.DERIVED,
            confidence=0.82,
            depends_on=[DependencySpec("ctx_jwt_alg", DependencySemantics.DERIVED_FROM)],
        )
        rv.remember(
            claim_id="ctx_onboarding_cite",
            subject="guide",
            predicate="cites",
            object_value="auth_docs",
            statement="Developer onboarding guide references the authentication specification.",
            source_id="dev-guide",
            authority=AuthorityLevel.SECONDARY,
            confidence=0.75,
            depends_on=[DependencySpec("ctx_jwt_alg", DependencySemantics.REFERENCES)],
        )
        rv.record_decision(
            decision_id="dec_deploy_jwt",
            summary="Shipped HS256 JWT validation middleware in API gateway",
            used_claims=["ctx_gateway_mw"],
            execution_status=DecisionStatus.EXECUTED,
            owner="release-bot",
        )
        health = rv.health().to_dict()
        strict = rv.retrieve("JWT", policy=RetrievalPolicy.STRICT).to_dict()

    return {
        "workspace_dir": str(root),
        "database_path": str(db_path),
        "workspace_id": RECORDING_WORKSPACE_ID,
        "auth_file": str(auth_md),
        "health": health,
        "strict_pre_drift_count": len(strict["items"]),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Initialize or reset the persistent pre-drift Reval recording workspace."
    )
    parser.add_argument(
        "--workspace-dir",
        default=str(DEFAULT_WORKSPACE_DIR),
        help=f"Target directory. Default: {DEFAULT_WORKSPACE_DIR}",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Remove existing recording directory first and recreate clean verified baseline.",
    )
    args = parser.parse_args(argv)
    summary = init_recording_workspace(args.workspace_dir, reset=args.reset)
    print(f"Initialized recording workspace ({summary['workspace_id']}):")
    print(f"  Store:      {summary['database_path']}")
    print(f"  Auth file:  {summary['auth_file']}")
    print(f"  Claims:     {summary['health']['status_counts']}")
    print(f"  Decisions:  {summary['health']['total_decisions']} verified pre-drift")
    print(f"  Strict hits for 'JWT': {summary['strict_pre_drift_count']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
