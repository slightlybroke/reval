"""Unit and integration tests for the Reval context integrity engine."""

from __future__ import annotations

from pathlib import Path

from reval import ClaimStatus, DecisionStatus, DependencySemantics, DependencySpec, RetrievalPolicy, Reval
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

        # Strict retrieval blocks stale claims while keeping unaffected verified ones
        strict = rv.retrieve("auth", policy=RetrievalPolicy.STRICT)
        assert [item.claim_id for item in strict.items] == ["c_doc_ref"]
        assert {b.claim_id for b in strict.blocked} == {"c_auth"}

        # Advisory retrieval includes stale claims with warnings
        advisory = rv.retrieve("HS256", policy=RetrievalPolicy.ADVISORY)
        assert {item.claim_id for item in advisory.items} == {"c_auth", "c_gateway"}
        assert all(item.warning for item in advisory.items)


def test_cascading_transitivity_and_supports_fallback() -> None:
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

        res = rv.register_source("src-b", "./b.md", "B v2")
        assert res.directly_stale_claims == ["claim_b"]
        assert res.cascaded_stale_claims == ["claim_a"]

        # claim_d retains verified support via claim_e and active src-a
        d_info = rv.inspect("claim_d")
        assert d_info["record"]["status"] == ClaimStatus.VERIFIED.value


def test_contradiction_detection_preserves_disputed_claims() -> None:
    with Reval.open(":memory:") as rv:
        rv.register_source("pol", "./pol.md", "Timeout 15m")
        rv.register_source("cfg", "./cfg.yaml", "Timeout 60m")

        first = rv.remember(
            claim_id="t1",
            subject="session",
            predicate="timeout",
            object_value="15",
            statement="Timeout is 15m.",
            source_id="pol",
        )
        assert first["status"] == ClaimStatus.VERIFIED.value

        second = rv.remember(
            claim_id="t2",
            subject="session",
            predicate="timeout",
            object_value="60",
            statement="Timeout is 60m.",
            source_id="cfg",
        )
        assert second["status"] == ClaimStatus.DISPUTED.value
        assert second["conflicts"] == ["t1"]

        # Both claims remain preserved and blocked under strict policy
        strict = rv.retrieve("Timeout", policy=RetrievalPolicy.STRICT)
        assert strict.items == []
        assert {b.claim_id for b in strict.blocked} == {"t1", "t2"}


def test_repair_preserves_history_and_restores_decision_when_clean() -> None:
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
            decision_id="dec_mw",
            summary="Use JWT middleware",
            used_claims=["c_auth"],
            execution_status=DecisionStatus.EXECUTED.value,
        )

        rv.register_source("auth-spec", "./auth.md", "RS256")
        assert rv.inspect("dec_mw")["record"]["integrity_status"] == DecisionStatus.NEEDS_REVIEW.value

        rep = rv.repair(
            claim_id="c_auth",
            new_statement="Auth uses RS256.",
            new_object_value="RS256",
            source_id="auth-spec",
            resolution_note="Updated after auth-spec v2 review",
        )
        assert rep.old_claim_id == "c_auth"
        assert rep.new_claim_id == "c_auth_v2"
        assert rep.resolved_tasks == 1
        assert rep.restored_decisions == ["dec_mw"]

        # Old version stays preserved as superseded
        assert rv.inspect("c_auth")["record"]["status"] == ClaimStatus.SUPERSEDED.value
        assert rv.inspect("dec_mw")["record"]["integrity_status"] == ClaimStatus.VERIFIED.value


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
