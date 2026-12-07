"""Unit and integration tests for the Reval context integrity engine."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
import relate

from reval import (
    AuthorityLevel,
    ClaimStatus,
    DecisionIntegrityStatus,
    DecisionStatus,
    DependencySemantics,
    DependencySpec,
    HistoricalMode,
    RetrievalPolicy,
    Reval,
    StoreLockedError,
    WorkspaceOwner,
)
from reval.cli import main as cli_main
from reval.seed import seed_demo_workspace


def test_source_drift_cascades_by_dependency_semantics() -> None:
    with Reval.open(":memory:") as rv:
        rv.register_source("auth-spec", "./docs/auth.md", "Use HS256 JWT")
        rv.register_source("sec-policy", "./docs/sec.md", "Require MFA")

        rv.remember(
            claim_id="c_auth",
            subject="auth",
            predicate="algo",
            object_value="HS256",
            statement="Auth uses HS256 JWT.",
            source_id="auth-spec",
        )
        rv.remember(
            claim_id="c_gateway",
            subject="gateway",
            predicate="validator",
            object_value="HS256",
            statement="Gateway validates HS256 JWT.",
            source_id="auth-spec",
            depends_on=[DependencySpec("c_auth", DependencySemantics.DERIVED_FROM)],
        )
        rv.remember(
            claim_id="c_doc_ref",
            subject="guide",
            predicate="mentions",
            object_value="auth",
            statement="Guide references auth architecture.",
            source_id="sec-policy",
            depends_on=[DependencySpec("c_auth", DependencySemantics.REFERENCES)],
        )
        rv.record_decision(
            decision_id="dec_1",
            summary="Deploy HS256 middleware",
            used_claims=["c_gateway"],
            execution_status=DecisionStatus.EXECUTED.value,
        )

        # Idempotent re-registration does not trigger invalidation
        noop = rv.register_source("auth-spec", "./docs/auth.md", "Use HS256 JWT")
        assert noop.changed is False

        # Actual drift triggers selective propagation
        update = rv.register_source("auth-spec", "./docs/auth.md", "Use RS256 OAuth2 + JWKS")
        assert update.changed is True
        assert set(update.directly_stale_claims) == {"c_auth", "c_gateway"}
        assert update.unaffected_reference_claims == ["c_doc_ref"]
        assert update.flagged_decisions == ["dec_1"]
        assert update.remediation_required_decisions == ["dec_1"]

        # Strict retrieval blocks stale claims while keeping unaffected verified ones
        strict = rv.retrieve("auth", policy=RetrievalPolicy.STRICT)
        assert [item.claim_id for item in strict.items] == ["c_doc_ref"]
        assert {b.claim_id for b in strict.blocked} == {"c_auth"}

        # Advisory retrieval includes stale claims with warnings
        advisory = rv.retrieve("HS256", policy=RetrievalPolicy.ADVISORY)
        assert {item.claim_id for item in advisory.items} == {"c_auth", "c_gateway"}
        assert all(item.warning for item in advisory.items)


def test_cascading_transitivity_cycles_and_supports_fallback() -> None:
    with Reval.open(":memory:") as rv:
        rv.register_source("src-a", "./a.md", "A v1")
        rv.register_source("src-b", "./b.md", "B v1")
        rv.register_source("src-e", "./e.md", "E v1")

        rv.remember(
            claim_id="claim_b",
            subject="service",
            predicate="mode",
            object_value="B1",
            statement="Fact B from src-b.",
            source_id="src-b",
        )
        rv.remember(
            claim_id="claim_e",
            subject="service",
            predicate="backup_mode",
            object_value="E1",
            statement="Independent fact E from src-e.",
            source_id="src-e",
        )
        rv.remember(
            claim_id="claim_a",
            subject="service",
            predicate="requires_b",
            object_value="A1",
            statement="Claim A requires B.",
            source_id="src-a",
            depends_on=[DependencySpec("claim_b", DependencySemantics.REQUIRES)],
        )
        rv.remember(
            claim_id="claim_d",
            subject="service",
            predicate="supported_or",
            object_value="D1",
            statement="Claim D supported by B or E.",
            source_id="src-a",
            depends_on=[
                DependencySpec("claim_b", DependencySemantics.SUPPORTS),
                DependencySpec("claim_e", DependencySemantics.SUPPORTS),
            ],
        )

        # Introduce a dependency cycle claim_b -> claim_a to ensure bounded traversal
        rv.store.execute(
            "MATCH (b:Claim {id: 'claim_b'}), (a:Claim {id: 'claim_a'}) "
            "CREATE (b)-[:DEPENDS_ON {semantics: 'requires'}]->(a)"
        )

        res = rv.register_source("src-b", "./b.md", "B v2")
        assert res.directly_stale_claims == ["claim_b"]
        assert res.cascaded_stale_claims == ["claim_a"]

        # claim_d retains verified support via claim_e and active src-a
        d_info = rv.inspect("claim_d")
        assert d_info["record"]["status"] == ClaimStatus.VERIFIED.value


def test_granular_markdown_section_matching_and_unavailable_source() -> None:
    with Reval.open(":memory:") as rv:
        doc_v1 = "## JWT Signing\nUse RS256.\n\n## Rate Limits\n100 req/min.\n"
        doc_v2 = "## JWT Signing\nUse RS256.\n\n## Rate Limits\n250 req/min.\n"
        rv.register_source("api-doc", "./docs/api.md", doc_v1)

        c_jwt = rv.remember(
            claim_id="c_jwt",
            subject="auth",
            predicate="algo",
            object_value="RS256",
            statement="JWT uses RS256.",
            source_id="api-doc",
            section_hint="JWT Signing",
        )
        assert c_jwt["confidence"] == 0.7
        assert c_jwt["authority"] == AuthorityLevel.SECONDARY.value

        rv.remember(
            claim_id="c_rate",
            subject="gateway",
            predicate="rate_limit",
            object_value="100",
            statement="Gateway rate limit is 100 req/min.",
            source_id="api-doc",
            section_hint="Rate Limits",
        )

        update = rv.register_source("api-doc", "./docs/api.md", doc_v2)
        assert update.analysis_mode == "granular_section"
        assert update.directly_stale_claims == ["c_rate"]
        assert update.unaffected_source_claims == ["c_jwt"]

        # Missing file marks remaining verified claim stale due to unavailability, never false/invalid
        unavail = rv.mark_source_unavailable("api-doc", reason="File removed from disk")
        assert unavail.analysis_mode == "source_unavailable"
        assert rv.inspect("c_jwt")["record"]["status"] == ClaimStatus.STALE.value


def test_evidence_backed_dispute_resolution_and_partial_conflicts() -> None:
    with Reval.open(":memory:") as rv:
        rv.register_source("pol", "./pol.md", "Timeout 15m")
        rv.register_source("cfg1", "./cfg1.yaml", "Timeout 60m")
        rv.register_source("cfg2", "./cfg2.yaml", "Timeout 30m")

        rv.remember(
            claim_id="t_pol",
            subject="session",
            predicate="timeout",
            object_value="15",
            statement="Timeout is 15m.",
            source_id="pol",
            authority=AuthorityLevel.AUTHORITATIVE,
        )
        rv.remember(
            claim_id="t_cfg1",
            subject="session",
            predicate="timeout",
            object_value="60",
            statement="Timeout is 60m.",
            source_id="cfg1",
        )
        rv.remember(
            claim_id="t_cfg2",
            subject="session",
            predicate="timeout",
            object_value="30",
            statement="Timeout is 30m.",
            source_id="cfg2",
        )
        rv.remember(
            claim_id="c_dep_on_cfg1",
            subject="proxy",
            predicate="buffer",
            object_value="60m",
            statement="Proxy buffer aligned with cfg1 60m timeout.",
            source_id="cfg1",
            depends_on=[DependencySpec("t_cfg1", DependencySemantics.REQUIRES)],
        )

        # Requires non-empty resolution_note and actor
        with pytest.raises(ValueError, match="resolution_note"):
            rv.resolve_dispute(winning_claim_id="t_pol", resolution_note="", actor="lead")

        # Partial resolution against t_cfg1 leaves t_pol disputed because t_cfg2 remains unresolved
        partial = rv.resolve_dispute(
            winning_claim_id="t_pol",
            target_conflict_ids=["t_cfg1"],
            resolution_note="Legacy cfg1 deprecated",
            actor="sec-lead",
        )
        assert partial.winning_status == ClaimStatus.DISPUTED.value
        assert partial.remaining_conflicts == ["t_cfg2"]
        assert rv.inspect("t_cfg1")["record"]["status"] == ClaimStatus.INVALID.value
        assert rv.inspect("c_dep_on_cfg1")["record"]["status"] == ClaimStatus.STALE.value

        # Resolve remaining conflict t_cfg2 -> t_pol now verified
        final = rv.resolve_dispute(
            winning_claim_id="t_pol",
            target_conflict_ids=["t_cfg2"],
            resolution_note="Security policy governs production timeout",
            actor="sec-lead",
        )
        assert final.winning_status == ClaimStatus.VERIFIED.value
        assert final.remaining_conflicts == []
        assert rv.inspect("t_pol")["record"]["status"] == ClaimStatus.VERIFIED.value


def test_decision_integrity_proposed_vs_executed_remediation() -> None:
    with Reval.open(":memory:") as rv:
        rv.register_source("auth-spec", "./auth.md", "HS256")
        rv.remember(
            claim_id="c_auth",
            subject="auth",
            predicate="algo",
            object_value="HS256",
            statement="Auth uses HS256.",
            source_id="auth-spec",
        )
        rv.record_decision(
            decision_id="dec_executed",
            summary="Deploy HS256 middleware",
            used_claims=["c_auth"],
            execution_status=DecisionStatus.EXECUTED,
        )
        rv.record_decision(
            decision_id="dec_proposed",
            summary="Draft HS256 middleware plan",
            used_claims=["c_auth"],
            execution_status=DecisionStatus.PROPOSED,
        )

        rv.register_source("auth-spec", "./auth.md", "RS256")
        assert rv.inspect("dec_executed")["record"]["integrity_status"] == DecisionIntegrityStatus.REMEDIATION_REQUIRED.value
        assert rv.inspect("dec_proposed")["record"]["integrity_status"] == DecisionIntegrityStatus.NEEDS_REVIEW.value

        rep = rv.repair(
            claim_id="c_auth",
            new_statement="Auth uses RS256.",
            new_object_value="RS256",
            source_id="auth-spec",
            resolution_note="Updated after auth-spec v2 review",
        )
        # Proposed restores automatically; executed stays remediation_required!
        assert rep.restored_decisions == ["dec_proposed"]
        assert rep.remediation_required_decisions == ["dec_executed"]
        assert rv.inspect("dec_proposed")["record"]["integrity_status"] == DecisionIntegrityStatus.VERIFIED.value
        assert rv.inspect("dec_executed")["record"]["integrity_status"] == DecisionIntegrityStatus.REMEDIATION_REQUIRED.value

        rem = rv.remediate_decision(
            decision_id="dec_executed",
            actor="platform-eng",
            remediation_note="Rolled out RS256 validator to API gateway",
            action_taken="Deployed PR #412",
        )
        assert rem.integrity_status == DecisionIntegrityStatus.REMEDIATED.value
        assert rv.inspect("dec_executed")["record"]["integrity_status"] == DecisionIntegrityStatus.REMEDIATED.value


def test_historical_reconstruction_across_all_lifecycle_states() -> None:
    with Reval.open(":memory:") as rv:
        rv.register_source("s1", "./s1.md", "v1", observed_at="2026-11-01T00:00:00Z")
        rv.register_source("s2", "./s2.md", "alt", observed_at="2026-11-01T00:00:00Z")

        # c_main: verified on Nov 1 -> stale on Nov 10 -> superseded on Nov 20
        rv.remember(
            claim_id="c_main",
            subject="auth",
            predicate="mode",
            object_value="HS256",
            statement="Auth mode HS256",
            source_id="s1",
            observed_at="2026-11-01T00:00:00Z",
        )
        # c_delayed: applicable Nov 1, but agent only learned/recorded it on Nov 12
        rv.remember(
            claim_id="c_delayed",
            subject="auth",
            predicate="aud",
            object_value="api",
            statement="Auth audience is api",
            source_id="s2",
            observed_at="2026-11-01T00:00:00Z",
            valid_from="2026-11-01T00:00:00Z",
            recorded_at="2026-11-12T00:00:00Z",
        )
        # c_arch: verified Nov 1 -> archived Nov 15
        rv.remember(
            claim_id="c_arch",
            subject="auth",
            predicate="legacy_header",
            object_value="X-Old",
            statement="Auth legacy header X-Old",
            source_id="s2",
            observed_at="2026-11-01T00:00:00Z",
        )
        rv.archive_claim("c_arch", actor="op", reason="Deprecated", timestamp="2026-11-15T00:00:00Z")

        # Contradictory pair -> disputed on Nov 5 -> resolved invalid/verified on Nov 18
        rv.remember(
            claim_id="c_disp_win",
            subject="auth",
            predicate="ttl",
            object_value="15m",
            statement="Auth token TTL 15m",
            source_id="s2",
            observed_at="2026-11-02T00:00:00Z",
        )
        rv.remember(
            claim_id="c_disp_lose",
            subject="auth",
            predicate="ttl",
            object_value="60m",
            statement="Auth token TTL 60m",
            source_id="s1",
            observed_at="2026-11-05T00:00:00Z",
        )
        rv.resolve_dispute(
            winning_claim_id="c_disp_win",
            resolution_note="15m required",
            actor="sec",
            timestamp="2026-11-18T00:00:00Z",
        )

        # Drift s1 on Nov 10 -> c_main becomes stale
        rv.register_source("s1", "./s1.md", "v2", observed_at="2026-11-10T00:00:00Z")
        # Repair c_main on Nov 20 -> c_main becomes superseded, c_main_v2 verified
        rv.repair(
            claim_id="c_main",
            new_statement="Auth mode RS256",
            new_object_value="RS256",
            source_id="s1",
            timestamp="2026-11-20T00:00:00Z",
        )

        # Nov 6 known_at: c_main verified, c_disp_win/c_disp_lose disputed, c_arch verified, c_delayed not yet known!
        nov6_known = rv.retrieve(
            "Auth",
            policy=RetrievalPolicy.HISTORICAL,
            as_of="2026-11-06T00:00:00Z",
            historical_mode=HistoricalMode.KNOWN_AT,
        )
        by_id_nov6 = {i.claim_id: i for i in nov6_known.items}
        assert by_id_nov6["c_main"].status == ClaimStatus.VERIFIED.value
        assert by_id_nov6["c_disp_win"].status == ClaimStatus.DISPUTED.value
        assert by_id_nov6["c_disp_lose"].status == ClaimStatus.DISPUTED.value
        assert by_id_nov6["c_arch"].status == ClaimStatus.VERIFIED.value
        assert "c_delayed" not in by_id_nov6

        # Nov 6 applicable_at: c_delayed WAS applicable even though learned later!
        nov6_app = rv.retrieve(
            "Auth",
            policy=RetrievalPolicy.HISTORICAL,
            as_of="2026-11-06T00:00:00Z",
            historical_mode=HistoricalMode.APPLICABLE_AT,
        )
        assert "c_delayed" in {i.claim_id for i in nov6_app.items}

        # Nov 11 known_at: c_main is reconstructed as STALE
        nov11 = rv.retrieve(
            "Auth",
            policy=RetrievalPolicy.HISTORICAL,
            as_of="2026-11-11T00:00:00Z",
            historical_mode=HistoricalMode.KNOWN_AT,
        )
        assert {i.claim_id: i.status for i in nov11.items}["c_main"] == ClaimStatus.STALE.value

        # Nov 21 known_at: shows terminal states (superseded, invalid, archived) + verified c_main_v2
        nov21_known = rv.retrieve(
            "Auth",
            policy=RetrievalPolicy.HISTORICAL,
            as_of="2026-11-21T00:00:00Z",
            historical_mode=HistoricalMode.KNOWN_AT,
        )
        s21 = {i.claim_id: i.status for i in nov21_known.items}
        assert s21["c_main"] == ClaimStatus.SUPERSEDED.value
        assert s21["c_main_v2"] == ClaimStatus.VERIFIED.value
        assert s21["c_disp_lose"] == ClaimStatus.INVALID.value
        assert s21["c_arch"] == ClaimStatus.ARCHIVED.value

        # Nov 21 applicable_at: excludes superseded, invalid, archived!
        nov21_app = rv.retrieve(
            "Auth",
            policy=RetrievalPolicy.HISTORICAL,
            as_of="2026-11-21T00:00:00Z",
            historical_mode=HistoricalMode.APPLICABLE_AT,
        )
        app_ids = {i.claim_id for i in nov21_app.items}
        assert {"c_main_v2", "c_disp_win", "c_delayed"} <= app_ids
        assert "c_main" not in app_ids
        assert "c_disp_lose" not in app_ids
        assert "c_arch" not in app_ids


def test_legacy_v1_schema_migration_and_store_locking(tmp_path: Path) -> None:
    legacy_db = tmp_path / "legacy_v1.rl"
    conn = relate.connect(str(legacy_db))
    conn.execute("CREATE (w:Workspace {id: 'engineering'})")
    conn.execute("CREATE (s:Source {id: 's1', uri: './s1.md', latest_revision: 1, active_revision_id: 'r1'})")
    conn.execute("CREATE (r:SourceRevision {id: 'r1', source_id: 's1', revision_number: 1, content_hash: 'abc', content: 'x', observed_at: '2026-11-01T00:00:00+00:00'})")
    conn.execute("CREATE (c:Claim {id: 'c_old', kind: 'fact', subject: 'auth', predicate: 'p', object_value: 'v', statement: 'Legacy claim', environment: 'production', status: 'verified', revision: 1, observed_at: '2026-11-01T00:00:00+00:00'})")
    conn.execute("MATCH (w:Workspace {id: 'engineering'}), (s:Source {id: 's1'}), (r:SourceRevision {id: 'r1'}), (c:Claim {id: 'c_old'}) CREATE (s)-[:BELONGS_TO]->(w), (s)-[:HAS_REVISION]->(r), (c)-[:BELONGS_TO]->(w)")
    conn.close()

    with Reval.open(legacy_db) as rv:
        health = rv.health()
        assert health.schema_version == 2
        info = rv.inspect("c_old")
        assert info["record"]["confidence"] == 0.7
        assert info["record"]["authority"] == AuthorityLevel.SECONDARY.value
        assert len(info["transitions"]) == 1

    # Single-owner thread serializes concurrent reads/writes and rejects external lock openers
    with WorkspaceOwner(legacy_db) as owner:
        with pytest.raises(StoreLockedError):
            Reval.open(legacy_db, read_only=True)

        with ThreadPoolExecutor(max_workers=8) as pool:
            futs = [pool.submit(owner.submit, lambda rv: rv.health().total_claims) for _ in range(16)]
            assert all(f.result() == 1 for f in futs)


def test_single_file_persistence_impact_and_cli(tmp_path: Path) -> None:
    db_file = tmp_path / "workspace.rl"
    seed_demo_workspace(db_file)
    assert db_file.is_file()

    with Reval.open(db_file, read_only=True) as rv:
        health = rv.health()
        assert health.total_sources == 4
        assert health.status_counts["stale"] == 2
        assert health.status_counts["disputed"] == 2
        assert health.status_counts["verified"] == 3
        assert health.decisions_needing_review == 1
        assert health.remediation_required_decisions == 1

        impact = rv.analyze_impact("auth-spec")
        assert {p.target_id for p in impact.affected_claims} == {
            "ctx_auth_signing",
            "ctx_token_validation",
        }
        assert [p.target_id for p in impact.flagged_decisions] == ["dec_gateway_jwt"]
        assert [p.target_id for p in impact.unaffected_references] == ["ctx_onboarding_ref"]

    # CLI commands succeed against the single-file Relate store (flags before or after subcommand)
    cli_db = tmp_path / "cli_seed.rl"
    assert cli_main(["seed", "--db", str(cli_db)]) == 0
    assert cli_db.is_file()
    assert cli_main(["--db", str(db_file), "health"]) == 0
    assert cli_main(["health", "--db", str(db_file), "--json"]) == 0
    assert cli_main(["--db", str(db_file), "impact", "auth-spec"]) == 0
    assert cli_main(["--db", str(db_file), "retrieve", "authentication", "--policy", "strict"]) == 0
    assert cli_main(["--db", str(db_file), "inspect", "ctx_token_validation"]) == 0


def test_transaction_rollback_and_persistence_recovery(tmp_path: Path) -> None:
    db_file = tmp_path / "recovery.rl"
    with Reval.open(db_file) as rv:
        rv.register_source("s1", "./s1.md", "v1")
        rv.remember(
            claim_id="c1",
            subject="svc",
            predicate="mode",
            object_value="safe",
            statement="Service uses safe mode.",
            source_id="s1",
        )
        # Simulate an interrupted mid-transaction failure
        with pytest.raises(RuntimeError, match="simulated crash"):
            with rv.store.transaction():
                rv.store.execute(
                    "MATCH (c:Claim {id: 'c1'}) SET c.status = 'invalid'"
                )
                raise RuntimeError("simulated crash")

        # Rolled back cleanly within same session
        assert rv.inspect("c1")["record"]["status"] == ClaimStatus.VERIFIED.value

    # Reopen cleanly from disk in read-only mode after restart
    with Reval.open(db_file, read_only=True) as rv_reopened:
        assert rv_reopened.inspect("c1")["record"]["status"] == ClaimStatus.VERIFIED.value
        assert rv_reopened.health().total_claims == 1
