"""Deterministic end-to-end Coding Agent lifecycle example for Reval."""

from __future__ import annotations

import tempfile
from pathlib import Path

from reval import (
    AuthorityLevel,
    DecisionStatus,
    DependencySemantics,
    DependencySpec,
    RetrievalPolicy,
    Reval,
)
from reval.sentinel import sync_file, sync_workspace_sources


def run_demo() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        docs = root / "docs"
        docs.mkdir()
        auth_md = docs / "auth.md"
        gateway_yaml = docs / "gateway.yaml"
        guide_md = docs / "guide.md"
        db_path = root / "agent_workspace.rl"

        auth_md.write_text("# Authentication\nTokens are signed using HS256 shared secrets.\n", encoding="utf-8")
        gateway_yaml.write_text("validator_mode: jwt_shared_secret\n", encoding="utf-8")
        guide_md.write_text("# Developer Guide\nSee docs/auth.md for authentication details.\n", encoding="utf-8")

        with Reval.open(db_path, workspace_id="coding-agent-demo") as rv:
            print("1. Registering source files and structured context claims...")
            sync_file(rv, source_id="auth-spec", file_path=auth_md, workspace_root=root)
            sync_file(rv, source_id="gateway-cfg", file_path=gateway_yaml, workspace_root=root)
            sync_file(rv, source_id="dev-guide", file_path=guide_md, workspace_root=root)

            rv.remember(
                claim_id="ctx_jwt_alg",
                subject="auth",
                predicate="signing_alg",
                object_value="HS256",
                statement="Authentication signs JWTs using HS256 shared secrets.",
                source_id="auth-spec",
                authority=AuthorityLevel.AUTHORITATIVE,
                confidence=0.85,
            )
            rv.remember(
                claim_id="ctx_gateway_mw",
                subject="api_gateway",
                predicate="middleware",
                object_value="hs256_validator",
                statement="Gateway middleware validates bearer tokens using the HS256 secret.",
                source_id="gateway-cfg",
                authority=AuthorityLevel.DERIVED,
                depends_on=[DependencySpec("ctx_jwt_alg", DependencySemantics.DERIVED_FROM)],
            )
            rv.remember(
                claim_id="ctx_onboarding_cite",
                subject="guide",
                predicate="cites",
                object_value="auth_docs",
                statement="Developer onboarding guide references authentication overview.",
                source_id="dev-guide",
                depends_on=[DependencySpec("ctx_jwt_alg", DependencySemantics.REFERENCES)],
            )
            dec = rv.record_decision(
                decision_id="dec_deploy_jwt",
                summary="Shipped HS256 JWT validation middleware in API gateway",
                used_claims=["ctx_gateway_mw"],
                execution_status=DecisionStatus.EXECUTED,
                owner="coding-agent",
            )
            print(f"   Recorded executed decision: {dec}")

            print("\n2. Initial strict retrieval before drift:")
            initial = rv.retrieve("JWT", policy=RetrievalPolicy.STRICT)
            print(f"   Returned {len(initial.items)} verified item(s); blocked {len(initial.blocked)}.")

            print("\n3. Modifying docs/auth.md on disk (HS256 -> RS256 + JWKS)...")
            auth_md.write_text(
                "# Authentication\nTokens are signed using RS256 and verified via rotating JWKS.\n",
                encoding="utf-8",
            )
            sync_results = [r for r in sync_workspace_sources(rv, workspace_root=root) if r.changed]
            update = sync_results[0]
            print(f"   Sentinel revision: {update.revision_id}")
            print(f"   Directly stale: {update.directly_stale_claims}")
            print(f"   Cascaded stale: {update.cascaded_stale_claims}")
            print(f"   Unaffected references: {update.unaffected_reference_claims}")
            print(f"   Executed decisions requiring remediation: {update.remediation_required_decisions}")

            print("\n4. Strict retrieval after drift (stale knowledge blocked; reference preserved):")
            after_drift = rv.retrieve("auth", policy=RetrievalPolicy.STRICT)
            print(f"   Returned: {[i.claim_id for i in after_drift.items]}")
            print(f"   Blocked:  {[(b.claim_id, b.status) for b in after_drift.blocked]}")

            print("\n5. Performing evidence-backed selective repair...")
            r1 = rv.repair(
                claim_id="ctx_jwt_alg",
                new_statement="Authentication signs JWTs using RS256 and rotating JWKS.",
                new_object_value="RS256_JWKS",
                source_id="auth-spec",
                resolution_note="Updated against auth.md v2",
                actor="coding-agent",
            )
            r2 = rv.repair(
                claim_id="ctx_gateway_mw",
                new_statement="Gateway middleware validates RS256 JWTs against JWKS endpoint.",
                new_object_value="rs256_jwks_validator",
                source_id="auth-spec",
                resolution_note="Aligned middleware specification with RS256",
                actor="coding-agent",
            )
            print(f"   Repaired claims: {r1.new_claim_id}, {r2.new_claim_id}")
            print(
                f"   Executed decision status before explicit remediation: "
                f"{rv.inspect('dec_deploy_jwt')['record']['integrity_status']}"
            )

            print("\n6. Updated strict retrieval & explicit simulated operator remediation:")
            repaired_ctx = rv.retrieve("RS256", policy=RetrievalPolicy.STRICT)
            print(f"   Returned verified items: {[i.claim_id for i in repaired_ctx.items]}")
            print(
                "   [Disclosure] Simulated operator remediation only: this example demonstrates "
                "recording remediation telemetry, not performing a real deployment or test suite run."
            )
            rem = rv.remediate_decision(
                decision_id="dec_deploy_jwt",
                actor="coding-agent",
                remediation_note=(
                    "[SIMULATED] Recorded operator remediation acknowledgment against RS256 JWKS claims "
                    "(no external deployment or test suite executed)"
                ),
                action_taken="[SIMULATED] Logged RS256 JWKS gateway remediation record",
            )
            print(f"   Decision after simulated remediation: {rem.integrity_status} ({rem.action_taken})")


if __name__ == "__main__":
    run_demo()
