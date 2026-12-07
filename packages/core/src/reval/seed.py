"""Deterministic workspace seed utility creating an inspectable `.rl` store."""

from __future__ import annotations

from pathlib import Path

from reval.engine import Reval
from reval.models import AuthorityLevel, DecisionStatus, DependencySemantics, DependencySpec


def seed_demo_workspace(database: str | Path) -> Path:
    """Create and populate a representative engineering context graph at `database`."""
    db_path = Path(database)
    if db_path.exists():
        db_path.unlink()

    with Reval.open(db_path, workspace_id="engineering") as rv:
        rv.register_source(
            source_id="auth-spec",
            uri="./docs/authentication.md",
            title="Authentication Specification",
            content="Authentication service issues HS256 JWT tokens with 60m expiry.",
            observed_at="2026-11-01T12:00:00+00:00",
        )
        rv.register_source(
            source_id="security-policy",
            uri="./policies/security.md",
            title="Production Security Policy",
            content="Session timeout is 15 minutes. Admin APIs require MFA.",
            observed_at="2026-11-05T09:00:00+00:00",
        )
        rv.register_source(
            source_id="legacy-gateway-cfg",
            uri="./config/legacy-gateway.yaml",
            title="Legacy Gateway Config",
            content="session_timeout_minutes: 60",
            observed_at="2026-11-10T14:00:00+00:00",
        )
        rv.register_source(
            source_id="billing-api",
            uri="./specs/billing-openapi.yaml",
            title="Billing OpenAPI Specification",
            content="Usage metering webhooks sign payloads with X-Billing-Signature-v2.",
            observed_at="2026-11-12T10:00:00+00:00",
        )

        # Core verified claims before specification drift
        rv.remember(
            claim_id="ctx_auth_signing",
            subject="authentication_service",
            predicate="signing_algorithm",
            object_value="HS256_JWT",
            statement="Authentication service issues HS256 JWT tokens.",
            source_id="auth-spec",
            authority=AuthorityLevel.AUTHORITATIVE,
            confidence=0.85,
            observed_at="2026-11-01T12:05:00+00:00",
        )
        rv.remember(
            claim_id="ctx_sec_mfa",
            subject="admin_endpoints",
            predicate="auth_requirement",
            object_value="MFA_REQUIRED",
            statement="Admin APIs require MFA under the production security policy.",
            source_id="security-policy",
            authority=AuthorityLevel.AUTHORITATIVE,
            confidence=0.9,
            observed_at="2026-11-05T09:10:00+00:00",
        )
        rv.remember(
            claim_id="ctx_token_validation",
            subject="api_gateway",
            predicate="validation_strategy",
            object_value="HS256_SHARED_SECRET",
            statement="API gateway validates bearer tokens with shared HS256 secret and enforces MFA on admin routes.",
            source_id="auth-spec",
            authority=AuthorityLevel.DERIVED,
            confidence=0.75,
            depends_on=[
                DependencySpec("ctx_auth_signing", DependencySemantics.DERIVED_FROM),
                DependencySpec("ctx_sec_mfa", DependencySemantics.CONSTRAINED_BY),
            ],
            observed_at="2026-11-06T11:00:00+00:00",
        )
        rv.remember(
            claim_id="ctx_onboarding_ref",
            subject="developer_onboarding",
            predicate="cites",
            object_value="auth_spec_overview",
            statement="Developer onboarding guide links to the authentication architecture overview.",
            source_id="security-policy",
            authority=AuthorityLevel.SECONDARY,
            confidence=0.7,
            depends_on=[
                DependencySpec("ctx_auth_signing", DependencySemantics.REFERENCES),
            ],
            observed_at="2026-11-07T08:00:00+00:00",
        )
        rv.remember(
            claim_id="ctx_billing_webhook",
            subject="billing_webhooks",
            predicate="signature_header",
            object_value="X-Billing-Signature-v2",
            statement="Billing webhooks use X-Billing-Signature-v2 for payload verification.",
            source_id="billing-api",
            authority=AuthorityLevel.AUTHORITATIVE,
            confidence=0.85,
            observed_at="2026-11-12T10:15:00+00:00",
        )

        # Contradictory session timeout claims across two sources -> disputed
        rv.remember(
            claim_id="ctx_timeout_policy",
            subject="session",
            predicate="timeout_minutes",
            object_value="15",
            statement="Session timeout is 15 minutes per production security policy.",
            source_id="security-policy",
            authority=AuthorityLevel.AUTHORITATIVE,
            confidence=0.85,
            observed_at="2026-11-05T09:20:00+00:00",
        )
        rv.remember(
            claim_id="ctx_timeout_gateway",
            subject="session",
            predicate="timeout_minutes",
            object_value="60",
            statement="Session timeout is 60 minutes in legacy gateway configuration.",
            source_id="legacy-gateway-cfg",
            authority=AuthorityLevel.SECONDARY,
            confidence=0.55,
            observed_at="2026-11-10T14:05:00+00:00",
        )

        # Recorded decisions linked to context claims
        rv.record_decision(
            decision_id="dec_gateway_jwt",
            summary="Deploy API gateway HS256 JWT validation middleware",
            used_claims=["ctx_token_validation"],
            execution_status=DecisionStatus.EXECUTED.value,
            owner="coding-agent",
        )
        rv.record_decision(
            decision_id="dec_billing_webhook_verifier",
            summary="Verify billing webhook signatures against X-Billing-Signature-v2",
            used_claims=["ctx_billing_webhook"],
            execution_status=DecisionStatus.EXECUTED.value,
            owner="coding-agent",
        )

        # Source drift: auth-spec upgrades to RS256 + JWKS rotation
        rv.register_source(
            source_id="auth-spec",
            uri="./docs/authentication.md",
            title="Authentication Specification",
            content="Authentication service issues RS256 OAuth2/JWT tokens validated via rotating JWKS.",
            observed_at="2026-12-06T10:30:00+00:00",
        )

    return db_path
