"""Core domain models and enumerations for Reval."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class ClaimStatus(str, Enum):
    """Explicit lifecycle states for a context record."""

    UNVERIFIED = "unverified"
    VERIFIED = "verified"
    STALE = "stale"
    DISPUTED = "disputed"
    REVALIDATING = "revalidating"
    INVALID = "invalid"
    SUPERSEDED = "superseded"
    ARCHIVED = "archived"


class FreshnessState(str, Enum):
    """Independent freshness dimension for context records."""

    FRESH = "fresh"
    STALE = "stale"
    EXPIRED = "expired"
    UNKNOWN = "unknown"


class AuthorityLevel(str, Enum):
    """Source authority classification kept separate from freshness and confidence."""

    AUTHORITATIVE = "authoritative"
    SECONDARY = "secondary"
    DERIVED = "derived"
    UNVERIFIED = "unverified"


class DependencySemantics(str, Enum):
    """Typed dependency edge semantics governing change propagation."""

    REQUIRES = "requires"
    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    DERIVED_FROM = "derived_from"
    CONSTRAINED_BY = "constrained_by"
    REFERENCES = "references"
    SUPERSEDES = "supersedes"


PROPAGATING_SEMANTICS: frozenset[str] = frozenset(
    {
        DependencySemantics.REQUIRES.value,
        DependencySemantics.DERIVED_FROM.value,
        DependencySemantics.CONSTRAINED_BY.value,
    }
)


class RetrievalPolicy(str, Enum):
    """Policy modes governing context retrieval behavior."""

    STRICT = "strict"
    ADVISORY = "advisory"
    HISTORICAL = "historical"


class HistoricalMode(str, Enum):
    """Semantics for historical retrieval queries."""

    KNOWN_AT = "known_at"
    APPLICABLE_AT = "applicable_at"


class DecisionStatus(str, Enum):
    """Execution lifecycle status for recorded agent decisions."""

    PROPOSED = "proposed"
    PENDING = "pending"
    EXECUTED = "executed"


class DecisionIntegrityStatus(str, Enum):
    """Integrity / remediation status for recorded agent decisions."""

    VERIFIED = "verified"
    NEEDS_REVIEW = "needs_review"
    REMEDIATION_REQUIRED = "remediation_required"
    REMEDIATED = "remediated"


@dataclass(frozen=True)
class DependencySpec:
    """Specification for an upstream dependency when registering a claim."""

    target_id: str
    semantics: DependencySemantics = DependencySemantics.REQUIRES


@dataclass(frozen=True)
class SourceUpdateResult:
    """Result of registering or updating a source revision."""

    source_id: str
    revision_id: str
    revision_number: int
    changed: bool
    directly_stale_claims: list[str] = field(default_factory=list)
    cascaded_stale_claims: list[str] = field(default_factory=list)
    unaffected_reference_claims: list[str] = field(default_factory=list)
    unaffected_source_claims: list[str] = field(default_factory=list)
    flagged_decisions: list[str] = field(default_factory=list)
    remediation_required_decisions: list[str] = field(default_factory=list)
    invalidation_event_id: str | None = None
    analysis_mode: str = "no_change"
    limitations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ImpactPath:
    """Explains why a downstream node is affected (or preserved) by a source change."""

    target_id: str
    target_kind: str
    target_status: str
    disposition: str
    path_ids: list[str]
    edge_chain: list[str]
    depth: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ImpactReport:
    """Full blast-radius analysis for a source in the context graph."""

    source_id: str
    active_revision_id: str | None
    affected_claims: list[ImpactPath] = field(default_factory=list)
    flagged_decisions: list[ImpactPath] = field(default_factory=list)
    unaffected_references: list[ImpactPath] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RetrievedItem:
    """Single context claim returned by policy-gated retrieval."""

    claim_id: str
    statement: str
    subject: str
    predicate: str
    object_value: str
    environment: str
    status: str
    revision: int
    freshness_state: str = FreshnessState.FRESH.value
    confidence: float = 0.7
    authority: str = AuthorityLevel.SECONDARY.value
    valid_from: str = ""
    valid_to: str | None = None
    observed_at: str = ""
    recorded_at: str = ""
    verified_at: str | None = None
    warning: str | None = None
    evidence_sources: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class BlockedItem:
    """Context claim withheld by retrieval policy."""

    claim_id: str
    statement: str
    status: str
    reason: str
    freshness_state: str = FreshnessState.STALE.value
    confidence: float = 0.4
    authority: str = AuthorityLevel.SECONDARY.value

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RetrievalResult:
    """Policy-evaluated response returned to an agent or operator."""

    query: str
    policy: str
    items: list[RetrievedItem] = field(default_factory=list)
    blocked: list[BlockedItem] = field(default_factory=list)
    as_of: str | None = None
    historical_mode: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class WorkspaceHealth:
    """Aggregate integrity health summary for a Reval workspace."""

    workspace_id: str
    database_path: str
    total_sources: int
    total_claims: int
    status_counts: dict[str, int]
    open_repair_tasks: int
    decisions_needing_review: int
    total_decisions: int
    remediation_required_decisions: int = 0
    schema_version: int = 2

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RepairResult:
    """Outcome of repairing a stale or disputed claim."""

    old_claim_id: str
    new_claim_id: str
    new_revision: int
    resolved_tasks: int
    downstream_pending_claims: list[str] = field(default_factory=list)
    restored_decisions: list[str] = field(default_factory=list)
    remediation_required_decisions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DisputeResolutionResult:
    """Outcome of resolving one or more conflicts for a disputed claim."""

    winning_claim_id: str
    winning_status: str
    invalidated_claim_ids: list[str]
    remaining_conflicts: list[str]
    resolution_event_id: str
    resolved_tasks: int
    cascaded_stale_claims: list[str] = field(default_factory=list)
    restored_decisions: list[str] = field(default_factory=list)
    remediation_required_decisions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DecisionRemediationResult:
    """Outcome of explicitly remediating an executed or flagged decision."""

    decision_id: str
    integrity_status: str
    actor: str
    remediation_note: str
    action_taken: str
    resolved_tasks: int
    remediated_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class GraphSnapshot:
    """Complete serializable graph export for Studio and external inspection."""

    workspace_id: str
    nodes: list[dict[str, Any]]
    edges: list[dict[str, Any]]
    summary: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
