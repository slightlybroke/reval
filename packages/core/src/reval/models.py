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


class DecisionStatus(str, Enum):
    """Execution and integrity state for recorded agent decisions."""

    PROPOSED = "proposed"
    EXECUTED = "executed"
    NEEDS_REVIEW = "needs_review"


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
    flagged_decisions: list[str] = field(default_factory=list)
    invalidation_event_id: str | None = None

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

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RetrievalResult:
    """Policy-evaluated response returned to an agent or operator."""

    query: str
    policy: str
    items: list[RetrievedItem] = field(default_factory=list)
    blocked: list[BlockedItem] = field(default_factory=list)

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

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
