"""Regression tests covering release-candidate audit findings in engine and Sentinel."""

from __future__ import annotations

from pathlib import Path

import pytest

from reval import (
    AuthorityLevel,
    ClaimStatus,
    DecisionIntegrityStatus,
    DecisionStatus,
    DependencySemantics,
    DependencySpec,
    Reval,
    WorkspaceOwner,
)
from reval.sentinel import SentinelWatcher, is_excluded_path, prepare_workspace_file, sync_file


def test_verified_against_consistency_and_source_revision_lineage() -> None:
    with Reval.open(":memory:") as rv:
        v1 = "## Auth\nUse RS256.\n\n## Limits\n100 req/min.\n"
        v2 = "## Auth\nUse RS256.\n\n## Limits\n250 req/min.\n"
        rv.register_source("api-spec", "./docs/api.md", v1, observed_at="2026-11-01T00:00:00Z")

        rv.remember(
            claim_id="c_auth",
            subject="auth",
            predicate="signing",
            object_value="RS256",
            statement="Auth signs tokens with RS256.",
            source_id="api-spec",
            section_hint="Auth",
            observed_at="2026-11-01T00:00:00Z",
        )
        rv.remember(
            claim_id="c_lim",
            subject="gateway",
            predicate="rate_limit",
            object_value="100",
            statement="Gateway allows 100 req/min.",
            source_id="api-spec",
            section_hint="Limits",
            observed_at="2026-11-01T00:00:00Z",
        )

        upd = rv.register_source("api-spec", "./docs/api.md", v2, observed_at="2026-11-10T00:00:00Z")
        assert upd.unaffected_source_claims == ["c_auth"]
        assert upd.directly_stale_claims == ["c_lim"]

        auth_info = rv.inspect("c_auth")
        assert auth_info["evidence"][0]["is_current_revision"] is True
        assert auth_info["evidence"][0]["revision_number"] == 2

        lim_info = rv.inspect("c_lim")
        assert lim_info["evidence"][0]["is_current_revision"] is False
        assert lim_info["evidence"][0]["revision_number"] == 1

        impact = rv.analyze_impact("api-spec")
        dispositions = {p.target_id: p.disposition for p in impact.affected_claims}
        assert dispositions["c_auth"] == "healthy_baseline"
        assert dispositions["c_lim"] == "needs_revalidation"

        snap = rv.export_graph()
        src_edges = {(e["source"], e["target"]): e["semantics"] for e in snap.edges if e["type"] == "SUPPORTED_BY"}
        assert src_edges[("api-spec", "c_auth")] == "supports_revision"
        assert src_edges[("api-spec", "c_lim")] == "superseded_revision"

        history = rv.list_source_revisions("api-spec")
        assert history["source"]["latest_revision"] == 2
        assert [r["revision_number"] for r in history["revisions"]] == [2, 1]
        assert history["revisions"][0]["is_active"] is True
        assert history["revisions"][0]["supersedes_revision_id"] == history["revisions"][1]["revision_id"]


def test_repair_preserves_executed_decision_basis_and_archives_claims() -> None:
    with Reval.open(":memory:") as rv:
        rv.register_source("spec", "./spec.md", "v1")
        rv.remember(
            claim_id="c1",
            subject="api",
            predicate="version",
            object_value="v1",
            statement="API runs v1.",
            source_id="spec",
        )
        rv.record_decision(
            decision_id="dec_exec",
            summary="Rolled out v1 SDK",
            used_claims=["c1", "c1"],
            execution_status=DecisionStatus.EXECUTED,
        )
        rv.record_decision(
            decision_id="dec_prop",
            summary="Draft v1 docs plan",
            used_claims=["c1"],
            execution_status=DecisionStatus.PROPOSED,
        )

        # Deduplicated USED_CONTEXT edges on dec_exec
        assert len(rv.inspect("dec_exec")["used_context"]) == 1

        rv.register_source("spec", "./spec.md", "v2")
        rep = rv.repair(
            claim_id="c1",
            new_statement="API runs v2.",
            new_object_value="v2",
            source_id="spec",
            resolution_note="Upgraded to v2",
        )
        assert rep.restored_decisions == ["dec_prop"]
        assert rep.remediation_required_decisions == ["dec_exec"]

        # Proposed decision moved to verified c1_v2 with historical marker on c1
        prop_ctx = {item["claim_id"]: item for item in rv.inspect("dec_prop")["used_context"]}
        assert prop_ctx["c1"]["historical"] is True
        assert prop_ctx["c1_v2"]["historical"] is False

        # Executed decision preserves its original non-historical reliance on c1 (not c1_v2)
        exec_info = rv.inspect("dec_exec")
        assert exec_info["record"]["integrity_status"] == DecisionIntegrityStatus.REMEDIATION_REQUIRED.value
        assert [item["claim_id"] for item in exec_info["used_context"]] == ["c1"]
        assert exec_info["used_context"][0]["historical"] is False

        # Source remains listed even when its only claim is archived/superseded
        rv.archive_claim("c1_v2", actor="op", reason="Retiring v2 endpoint")
        assert rv.inspect("c1_v2")["record"]["status"] == ClaimStatus.ARCHIVED.value
        sources = {s["id"]: s for s in rv.list_sources()}
        assert sources["spec"]["linked_claims"] == 0


def test_dispute_evidence_policy_and_revalidation_request() -> None:
    with Reval.open(":memory:") as rv:
        rv.register_source("s1", "./s1.md", "Timeout 15m")
        rv.register_source("s2", "./s2.md", "Timeout 30m")
        rv.register_source("s3", "./s3.md", "Confirmed timeout 15m")

        rv.remember(
            claim_id="c_win",
            subject="auth",
            predicate="timeout",
            object_value="15m",
            statement="Timeout is 15m.",
            source_id="s1",
            required_evidence=2,
            authority=AuthorityLevel.AUTHORITATIVE,
        )
        rv.remember(
            claim_id="c_lose",
            subject="auth",
            predicate="timeout",
            object_value="30m",
            statement="Timeout is 30m.",
            source_id="s2",
        )

        # Cannot resolve without satisfying required_evidence=2
        with pytest.raises(ValueError, match="requires 2 active evidence source"):
            rv.resolve_dispute(
                winning_claim_id="c_win",
                resolution_note="Need corroboration",
                actor="sec-lead",
            )

        res = rv.resolve_dispute(
            winning_claim_id="c_win",
            resolution_note="Corroborated by audit log s3",
            actor="sec-lead",
            evidence_source_id="s3",
        )
        assert res.winning_status == ClaimStatus.VERIFIED.value
        assert rv.check_context("c_win")["strict_eligible"] is True

        # Explicit revalidation request moves claim to revalidating and blocks strict retrieval
        reval_state = rv.request_revalidation("c_win", reason="Periodic audit", actor="sec-lead")
        assert reval_state["status"] == ClaimStatus.REVALIDATING.value
        assert rv.check_context("c_win")["strict_eligible"] is False


def test_sentinel_ignored_dirs_walk_pruning_and_symlink_safety(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "outside_secret.txt"
    outside.write_text("TOP_SECRET=123", encoding="utf-8")

    (root / ".git").mkdir()
    (root / ".git" / "config").write_text("[core]", encoding="utf-8")
    (root / "node_modules").mkdir()
    (root / "node_modules" / "pkg.md").write_text("ignore me", encoding="utf-8")
    (root / "docs").mkdir()
    (root / "docs" / "guide.md").write_text("# Guide\nHello", encoding="utf-8")

    assert is_excluded_path(root / ".git", root)[0] is True
    assert is_excluded_path(root / "node_modules" / "pkg.md", root)[0] is True

    _, uri, content = prepare_workspace_file("docs/guide.md", root)
    assert uri == "./docs/guide.md"
    assert "Hello" in content

    with Reval.open(":memory:") as rv:
        # Traversal refused via prepare_workspace_file
        with pytest.raises(ValueError, match="escapes workspace root"):
            prepare_workspace_file("../outside_secret.txt", root)

        # Symlink pointing outside workspace must be rejected if OS supports symlinks
        link_file = root / "docs" / "leak.md"
        try:
            link_file.symlink_to(outside)
        except OSError:
            pass
        else:
            with pytest.raises(ValueError, match="escapes workspace root"):
                sync_file(rv, source_id="leak", file_path=link_file, workspace_root=root)

    # SentinelWatcher auto-registration must prune IGNORED_DIRS and register real docs only
    db_file = tmp_path / "sentinel_walk.rl"
    with WorkspaceOwner(db_file) as owner:
        watcher = SentinelWatcher(owner, workspace_root=root, watch_paths=[root], auto_register=True)
        watcher.initial_sync()
        sources = owner.submit(lambda rv: rv.list_sources())
        uris = {s["uri"] for s in sources}
        assert "./docs/guide.md" in uris
        assert not any(".git" in u or "node_modules" in u or "outside_secret" in u for u in uris)
