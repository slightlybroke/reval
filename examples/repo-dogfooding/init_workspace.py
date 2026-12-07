"""Initialize an isolated Reval dogfooding workspace from real repository documents."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any

from reval import (
    AuthorityLevel,
    DecisionStatus,
    DependencySemantics,
    DependencySpec,
    Reval,
)
from reval.sentinel import sync_file

REPO_ROOT = Path(__file__).resolve().parents[2]
DOGFOOD_WORKSPACE_ID = "reval-dogfooding"

TRACKED_REPO_DOCS: tuple[tuple[str, str, str], ...] = (
    ("agents-md", "AGENTS.md", "Reval Repository Guardrails"),
    ("readme-md", "README.md", "Reval Product README"),
    ("product-vision", "docs/product/vision.md", "Reval Product Vision"),
    ("arch-overview", "docs/architecture/overview.md", "Reval Architecture Overview"),
    ("pyproject-toml", "pyproject.toml", "Package & Dependency Manifest"),
)


def stage_isolated_docs(target_dir: Path, *, repo_root: Path = REPO_ROOT) -> Path:
    """Copy canonical repository docs into an isolated directory without modifying originals."""
    target_dir = target_dir.resolve()
    if target_dir == repo_root.resolve():
        raise ValueError("Refusing to stage isolated dogfooding docs directly over canonical repository root.")
    target_dir.mkdir(parents=True, exist_ok=True)
    for _, rel_path, _ in TRACKED_REPO_DOCS:
        src = repo_root / rel_path
        if not src.is_file():
            raise FileNotFoundError(f"Expected canonical repository file '{src}' not found.")
        dst = target_dir / rel_path
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return target_dir


def initialize_dogfooding_workspace(
    *,
    db_path: Path,
    workspace_dir: Path,
    repo_root: Path = REPO_ROOT,
    stage_docs: bool = True,
    workspace_id: str = DOGFOOD_WORKSPACE_ID,
) -> dict[str, Any]:
    """Seed an isolated Relate `.rl` store with context claims, evidence, dependencies, and decisions."""
    docs_root = stage_isolated_docs(workspace_dir, repo_root=repo_root) if stage_docs else workspace_dir.resolve()
    db_file = Path(db_path).resolve()
    if db_file.exists():
        db_file.unlink()

    with Reval.open(db_file, workspace_id=workspace_id) as rv:
        for sid, rel_path, title in TRACKED_REPO_DOCS:
            sync_file(
                rv,
                source_id=sid,
                file_path=docs_root / rel_path,
                workspace_root=docs_root,
                title=title,
            )

        rv.remember(
            claim_id="repo_storage_mode",
            subject="relate_engine",
            predicate="storage_mode",
            object_value="single_file_rl",
            statement="Reval uses Relate in single-file (.rl) mode for persistent workspaces and :memory: for unit tests.",
            source_id="agents-md",
            authority=AuthorityLevel.AUTHORITATIVE,
            confidence=0.95,
            section_hint="Architecture & Engineering Guardrails",
        )
        rv.remember(
            claim_id="repo_cypher_binding",
            subject="relate_queries",
            predicate="parameterization",
            object_value="dollar_param_only",
            statement="All Relate Cypher statements must use $param bindings and never interpolate strings.",
            source_id="agents-md",
            authority=AuthorityLevel.AUTHORITATIVE,
            confidence=0.95,
            section_hint="Architecture & Engineering Guardrails",
        )
        rv.remember(
            claim_id="repo_verify_cmd",
            subject="verification_gate",
            predicate="test_suite",
            object_value="pytest",
            statement="Run pytest after every code change and preserve reproducible reval seed behavior.",
            source_id="agents-md",
            authority=AuthorityLevel.AUTHORITATIVE,
            confidence=0.9,
            section_hint="Verification",
        )
        rv.remember(
            claim_id="repo_dep_semantics",
            subject="dependency_graph",
            predicate="edge_semantics",
            object_value="propagating_vs_reference",
            statement="Reval distinguishes propagating edges (requires, derived_from, constrained_by) from supports and non-cascading references.",
            source_id="product-vision",
            authority=AuthorityLevel.AUTHORITATIVE,
            confidence=0.9,
            section_hint="07. Core product capabilities",
        )
        rv.remember(
            claim_id="repo_pkg_runtime",
            subject="package_manifest",
            predicate="runtime_requirements",
            object_value="python>=3.11_relate>=1.5.0",
            statement="reval-engine requires Python >=3.11 with core dependencies relate-db>=1.5.0,<2 and httpx>=0.27.0,<1.",
            source_id="pyproject-toml",
            authority=AuthorityLevel.AUTHORITATIVE,
            confidence=0.9,
        )
        rv.remember(
            claim_id="repo_single_owner",
            subject="workspace_concurrency",
            predicate="ownership_model",
            object_value="WorkspaceOwner_single_thread",
            statement="WorkspaceOwner executes all single-file .rl queries and writes on one dedicated worker thread with .server.json sidecar discovery.",
            source_id="arch-overview",
            authority=AuthorityLevel.DERIVED,
            confidence=0.85,
            depends_on=[
                DependencySpec("repo_storage_mode", DependencySemantics.DERIVED_FROM),
                DependencySpec("repo_cypher_binding", DependencySemantics.CONSTRAINED_BY),
            ],
        )
        rv.remember(
            claim_id="repo_mcp_bridge",
            subject="mcp_server",
            predicate="transport_integration",
            object_value="stdio_and_http_bridge",
            statement="Reval MCP stdio server keeps stdout pure JSON-RPC and routes concurrent tool calls through an active WorkspaceOwner HTTP server.",
            source_id="arch-overview",
            authority=AuthorityLevel.DERIVED,
            confidence=0.85,
            depends_on=[
                DependencySpec("repo_single_owner", DependencySemantics.REQUIRES),
                DependencySpec("repo_pkg_runtime", DependencySemantics.REQUIRES),
            ],
        )
        rv.remember(
            claim_id="repo_readme_ref",
            subject="onboarding_docs",
            predicate="cites_architecture",
            object_value="readme_overview",
            statement="README.md summarizes Relate storage mode, CLI setup, and Studio workflows.",
            source_id="readme-md",
            authority=AuthorityLevel.SECONDARY,
            confidence=0.8,
            depends_on=[DependencySpec("repo_storage_mode", DependencySemantics.REFERENCES)],
        )

        rv.record_decision(
            decision_id="dec_arch_single_owner",
            summary="Ship single-owner WorkspaceOwner serialized queue for .rl stores",
            used_claims=["repo_single_owner"],
            execution_status=DecisionStatus.EXECUTED,
            owner="reval-core-team",
        )
        rv.record_decision(
            decision_id="dec_mcp_assistant_adoption",
            summary="Expose Reval MCP tools to coding assistants over stdio and live HTTP sidecar bridge",
            used_claims=["repo_mcp_bridge"],
            execution_status=DecisionStatus.PROPOSED,
            owner="reval-core-team",
        )

        health = rv.health().to_dict()

    return {
        "workspace_dir": str(docs_root),
        "db_path": str(db_file),
        "workspace_id": workspace_id,
        "health": health,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Initialize an isolated Reval dogfooding workspace.")
    parser.add_argument(
        "--workspace-dir",
        default=str(Path(__file__).resolve().parent / ".reval" / "docs"),
        help="Isolated directory where canonical docs are copied.",
    )
    parser.add_argument(
        "--db",
        default=str(Path(__file__).resolve().parent / ".reval" / "repo_context.rl"),
        help="Output path for the isolated .rl Relate store.",
    )
    args = parser.parse_args(argv)
    summary = initialize_dogfooding_workspace(
        db_path=Path(args.db),
        workspace_dir=Path(args.workspace_dir),
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
