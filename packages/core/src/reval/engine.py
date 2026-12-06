"""Core context integrity engine built over Relate."""

from __future__ import annotations

import hashlib
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from reval.graph import RelateStore
from reval.models import (
    PROPAGATING_SEMANTICS,
    BlockedItem,
    ClaimStatus,
    DecisionStatus,
    DependencySemantics,
    DependencySpec,
    ImpactPath,
    ImpactReport,
    RepairResult,
    RetrievalPolicy,
    RetrievalResult,
    RetrievedItem,
    SourceUpdateResult,
    WorkspaceHealth,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:10]}"


class Reval:
    """Embedded context integrity control plane backed by a single-file Relate graph."""

    def __init__(
        self,
        store: RelateStore,
        workspace_id: str = "engineering",
    ) -> None:
        self.store = store
        self.workspace_id = workspace_id
        if not store.read_only:
            self._ensure_workspace()

    @classmethod
    def open(
        cls,
        database: str | Path = ":memory:",
        *,
        workspace_id: str = "engineering",
        read_only: bool = False,
    ) -> Reval:
        """Open a Reval workspace stored in a single `.rl` file or `:memory:`."""
        store = RelateStore(database=database, read_only=read_only)
        return cls(store=store, workspace_id=workspace_id)

    def close(self) -> None:
        """Close the underlying Relate database connection."""
        self.store.close()

    def __enter__(self) -> Reval:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _ensure_workspace(self) -> None:
        self.store.execute(
            """
            MERGE (w:Workspace {id: $workspace_id})
            ON CREATE SET w.created_at = $now
            """,
            {"workspace_id": self.workspace_id, "now": _utc_now()},
        )

    def register_source(
        self,
        source_id: str,
        uri: str,
        content: str,
        *,
        title: str | None = None,
        observed_at: str | None = None,
    ) -> SourceUpdateResult:
        """Register a source or record a new revision when its content changes."""
        now = observed_at or _utc_now()
        digest = _sha256(content)
        existing = self.store.single(
            """
            MATCH (s:Source {id: $source_id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            OPTIONAL MATCH (s)-[:HAS_REVISION]->(r:SourceRevision {id: s.active_revision_id})
            RETURN s.latest_revision AS latest_rev,
                   s.active_revision_id AS active_rev_id,
                   r.content_hash AS active_hash
            """,
            {"source_id": source_id, "workspace_id": self.workspace_id},
        )

        if existing and existing["active_hash"] == digest:
            return SourceUpdateResult(
                source_id=source_id,
                revision_id=existing["active_rev_id"],
                revision_number=int(existing["latest_rev"]),
                changed=False,
            )

        prev_rev_id = existing["active_rev_id"] if existing else None
        next_rev_num = int(existing["latest_rev"]) + 1 if existing else 1
        rev_id = f"rev_{source_id}_v{next_rev_num}"

        with self.store.transaction():
            self.store.execute(
                """
                MATCH (w:Workspace {id: $workspace_id})
                MERGE (s:Source {id: $source_id})
                ON CREATE SET
                    s.uri = $uri,
                    s.title = $title,
                    s.created_at = $now,
                    s.latest_revision = $rev_num,
                    s.active_revision_id = $rev_id
                ON MATCH SET
                    s.uri = $uri,
                    s.title = coalesce($title, s.title),
                    s.updated_at = $now,
                    s.latest_revision = $rev_num,
                    s.active_revision_id = $rev_id
                MERGE (s)-[:BELONGS_TO]->(w)
                CREATE (r:SourceRevision {
                    id: $rev_id,
                    source_id: $source_id,
                    revision_number: $rev_num,
                    content_hash: $digest,
                    content: $content,
                    observed_at: $now
                })
                CREATE (s)-[:HAS_REVISION]->(r)
                """,
                {
                    "workspace_id": self.workspace_id,
                    "source_id": source_id,
                    "uri": uri,
                    "title": title or source_id,
                    "now": now,
                    "rev_num": next_rev_num,
                    "rev_id": rev_id,
                    "digest": digest,
                    "content": content,
                },
            )
            if prev_rev_id:
                self.store.execute(
                    """
                    MATCH (new_r:SourceRevision {id: $new_id})
                    MATCH (old_r:SourceRevision {id: $old_id})
                    CREATE (new_r)-[:SUPERSEDES]->(old_r)
                    """,
                    {"new_id": rev_id, "old_id": prev_rev_id},
                )

            if not prev_rev_id:
                return SourceUpdateResult(
                    source_id=source_id,
                    revision_id=rev_id,
                    revision_number=next_rev_num,
                    changed=True,
                )

            return self._propagate_source_invalidation(
                source_id=source_id,
                old_revision_id=prev_rev_id,
                new_revision_id=rev_id,
                now=now,
            )

    def _propagate_source_invalidation(
        self,
        *,
        source_id: str,
        old_revision_id: str,
        new_revision_id: str,
        now: str,
    ) -> SourceUpdateResult:
        """Mark directly affected claims stale and traverse propagating dependencies."""
        event_id = _new_id("inv")
        self.store.execute(
            """
            MATCH (r:SourceRevision {id: $new_rev_id})
            MATCH (w:Workspace {id: $workspace_id})
            CREATE (e:InvalidationEvent {
                id: $event_id,
                source_id: $source_id,
                previous_revision_id: $old_rev_id,
                new_revision_id: $new_rev_id,
                created_at: $now
            })
            CREATE (r)-[:TRIGGERED]->(e)
            CREATE (e)-[:BELONGS_TO]->(w)
            """,
            {
                "event_id": event_id,
                "source_id": source_id,
                "old_rev_id": old_revision_id,
                "new_rev_id": new_revision_id,
                "workspace_id": self.workspace_id,
                "now": now,
            },
        )

        direct_rows = self.store.query(
            """
            MATCH (c:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            MATCH (c)-[:SUPPORTED_BY]->(:Evidence)-[:DERIVED_FROM]->(old_r:SourceRevision {id: $old_rev_id})
            WHERE c.status IN ['verified', 'unverified', 'disputed', 'revalidating']
            RETURN DISTINCT c.id AS claim_id
            """,
            {"workspace_id": self.workspace_id, "old_rev_id": old_revision_id},
        )

        direct_stale: list[str] = []
        queue: deque[str] = deque()
        visited: set[str] = set()

        for row in direct_rows:
            cid = row["claim_id"]
            if self._has_alternative_verified_support(cid, invalidated_ids={cid}):
                continue
            self._mark_claim_stale(
                cid,
                reason=f"Supporting source '{source_id}' updated to {new_revision_id}",
                event_id=event_id,
                now=now,
            )
            direct_stale.append(cid)
            visited.add(cid)
            queue.append(cid)

        cascaded_stale: list[str] = []
        unaffected_refs: set[str] = set()

        while queue:
            upstream_id = queue.popleft()
            dependents = self.store.query(
                """
                MATCH (down:Claim)-[r:DEPENDS_ON]->(up:Claim {id: $upstream_id})
                WHERE NOT down.status IN ['superseded', 'archived', 'invalid']
                RETURN down.id AS claim_id, r.semantics AS semantics
                """,
                {"upstream_id": upstream_id},
            )
            for dep in dependents:
                dep_id = dep["claim_id"]
                sem = dep["semantics"] or DependencySemantics.REQUIRES.value
                if sem == DependencySemantics.REFERENCES.value:
                    unaffected_refs.add(dep_id)
                    continue
                if dep_id in visited:
                    continue
                if sem == DependencySemantics.SUPPORTS.value and self._has_alternative_verified_support(
                    dep_id, invalidated_ids=visited
                ):
                    continue
                if sem in PROPAGATING_SEMANTICS or sem == DependencySemantics.SUPPORTS.value:
                    self._mark_claim_stale(
                        dep_id,
                        reason=f"Upstream dependency '{upstream_id}' ({sem}) became stale",
                        event_id=event_id,
                        now=now,
                    )
                    cascaded_stale.append(dep_id)
                    visited.add(dep_id)
                    queue.append(dep_id)

        flagged_decisions = self._flag_affected_decisions(
            affected_claim_ids=list(visited),
            event_id=event_id,
            now=now,
        )

        return SourceUpdateResult(
            source_id=source_id,
            revision_id=new_revision_id,
            revision_number=int(new_revision_id.rsplit("_v", 1)[-1]),
            changed=True,
            directly_stale_claims=sorted(direct_stale),
            cascaded_stale_claims=sorted(cascaded_stale),
            unaffected_reference_claims=sorted(unaffected_refs - visited),
            flagged_decisions=sorted(flagged_decisions),
            invalidation_event_id=event_id,
        )

    def _has_alternative_verified_support(self, claim_id: str, *, invalidated_ids: set[str]) -> bool:
        """Check whether a claim still has active verified evidence or supports edges."""
        ev_rows = self.store.query(
            """
            MATCH (c:Claim {id: $claim_id})-[:SUPPORTED_BY]->(:Evidence)-[:DERIVED_FROM]->(r:SourceRevision)
            MATCH (s:Source)-[:HAS_REVISION]->(r)
            WHERE s.active_revision_id = r.id
            RETURN count(r) AS current_support
            """,
            {"claim_id": claim_id},
        )
        if ev_rows and int(ev_rows[0]["current_support"]) > 0:
            return True

        sup_rows = self.store.query(
            """
            MATCH (c:Claim {id: $claim_id})-[:DEPENDS_ON {semantics: 'supports'}]->(other:Claim)
            WHERE other.status = 'verified' AND NOT other.id IN $excluded
            RETURN count(other) AS alt_support
            """,
            {"claim_id": claim_id, "excluded": list(invalidated_ids)},
        )
        return bool(sup_rows and int(sup_rows[0]["alt_support"]) > 0)

    def _mark_claim_stale(self, claim_id: str, *, reason: str, event_id: str, now: str) -> None:
        task_id = _new_id("task")
        self.store.execute(
            """
            MATCH (c:Claim {id: $claim_id})
            MATCH (e:InvalidationEvent {id: $event_id})
            SET c.status = 'stale',
                c.stale_reason = $reason,
                c.updated_at = $now
            CREATE (e)-[:AFFECTS]->(c)
            """,
            {"claim_id": claim_id, "event_id": event_id, "reason": reason, "now": now},
        )
        self._ensure_open_repair_task(target_label="Claim", target_id=claim_id, reason=reason, now=now, task_id=task_id)

    def _ensure_open_repair_task(
        self,
        *,
        target_label: str,
        target_id: str,
        reason: str,
        now: str,
        task_id: str,
    ) -> None:
        if target_label not in {"Claim", "Decision"}:
            raise ValueError(f"Unsupported repair target label: {target_label}")

        existing = self.store.single(
            """
            MATCH (t:RepairTask)-[:FOR_TARGET]->(n)
            WHERE $target_label IN labels(n)
              AND n.id = $target_id
              AND t.status = 'open'
            RETURN t.id AS id
            """,
            {"target_label": target_label, "target_id": target_id},
        )
        if existing:
            return
        self.store.execute(
            """
            MATCH (n)
            WHERE $target_label IN labels(n) AND n.id = $target_id
            MATCH (w:Workspace {id: $workspace_id})
            CREATE (t:RepairTask {
                id: $task_id,
                target_id: $target_id,
                target_kind: $target_kind,
                status: 'open',
                reason: $reason,
                created_at: $now
            })
            CREATE (t)-[:FOR_TARGET]->(n)
            CREATE (t)-[:BELONGS_TO]->(w)
            """,
            {
                "target_label": target_label,
                "target_id": target_id,
                "target_kind": target_label.lower(),
                "workspace_id": self.workspace_id,
                "task_id": task_id,
                "reason": reason,
                "now": now,
            },
        )

    def _flag_affected_decisions(
        self,
        *,
        affected_claim_ids: list[str],
        event_id: str,
        now: str,
    ) -> list[str]:
        if not affected_claim_ids:
            return []
        rows = self.store.query(
            """
            MATCH (d:Decision)-[u:USED_CONTEXT]->(c:Claim)
            WHERE c.id IN $claim_ids AND coalesce(u.historical, false) = false
            RETURN DISTINCT d.id AS decision_id
            """,
            {"claim_ids": affected_claim_ids},
        )
        flagged: list[str] = []
        for row in rows:
            did = row["decision_id"]
            self.store.execute(
                """
                MATCH (d:Decision {id: $did})
                MATCH (e:InvalidationEvent {id: $event_id})
                SET d.integrity_status = $status,
                    d.updated_at = $now
                MERGE (e)-[:AFFECTS]->(d)
                """,
                {
                    "did": did,
                    "event_id": event_id,
                    "status": DecisionStatus.NEEDS_REVIEW.value,
                    "now": now,
                },
            )
            self._ensure_open_repair_task(
                target_label="Decision",
                target_id=did,
                reason="Underlying context relied upon by decision became stale",
                now=now,
                task_id=_new_id("task"),
            )
            flagged.append(did)
        return flagged

    def remember(
        self,
        *,
        claim_id: str,
        subject: str,
        predicate: str,
        object_value: str,
        statement: str,
        source_id: str,
        kind: str = "fact",
        environment: str = "production",
        verification_policy: str = "strict",
        depends_on: list[DependencySpec] | None = None,
        observed_at: str | None = None,
    ) -> dict[str, Any]:
        """Register a structured context claim linked to active source evidence."""
        now = observed_at or _utc_now()
        source_row = self.store.single(
            """
            MATCH (s:Source {id: $source_id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN s.active_revision_id AS active_rev_id
            """,
            {"source_id": source_id, "workspace_id": self.workspace_id},
        )
        if not source_row or not source_row["active_rev_id"]:
            raise ValueError(f"Unknown source '{source_id}' in workspace '{self.workspace_id}'.")

        rev_id = source_row["active_rev_id"]
        evidence_id = f"ev_{claim_id}_{rev_id}"

        with self.store.transaction():
            conflicts = self.store.query(
                """
                MATCH (other:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
                WHERE other.id <> $claim_id
                  AND other.subject = $subject
                  AND other.predicate = $predicate
                  AND other.environment = $environment
                  AND other.object_value <> $object_value
                  AND NOT other.status IN ['superseded', 'archived', 'invalid']
                RETURN other.id AS id
                """,
                {
                    "workspace_id": self.workspace_id,
                    "claim_id": claim_id,
                    "subject": subject,
                    "predicate": predicate,
                    "environment": environment,
                    "object_value": object_value,
                },
            )
            initial_status = (
                ClaimStatus.DISPUTED.value if conflicts else ClaimStatus.VERIFIED.value
            )

            self.store.execute(
                """
                MATCH (w:Workspace {id: $workspace_id})
                MATCH (r:SourceRevision {id: $rev_id})
                CREATE (c:Claim {
                    id: $claim_id,
                    kind: $kind,
                    subject: $subject,
                    predicate: $predicate,
                    object_value: $object_value,
                    statement: $statement,
                    environment: $environment,
                    status: $status,
                    revision: 1,
                    verification_policy: $policy,
                    observed_at: $now,
                    verified_at: $verified_at,
                    valid_from: $now
                })
                CREATE (e:Evidence {
                    id: $evidence_id,
                    source_id: $source_id,
                    revision_id: $rev_id,
                    recorded_at: $now
                })
                CREATE (c)-[:BELONGS_TO]->(w)
                CREATE (c)-[:SUPPORTED_BY]->(e)
                CREATE (e)-[:DERIVED_FROM]->(r)
                """,
                {
                    "workspace_id": self.workspace_id,
                    "rev_id": rev_id,
                    "claim_id": claim_id,
                    "kind": kind,
                    "subject": subject,
                    "predicate": predicate,
                    "object_value": object_value,
                    "statement": statement,
                    "environment": environment,
                    "status": initial_status,
                    "policy": verification_policy,
                    "now": now,
                    "verified_at": now if initial_status == ClaimStatus.VERIFIED.value else None,
                    "evidence_id": evidence_id,
                    "source_id": source_id,
                },
            )

            for dep in depends_on or []:
                self.store.execute(
                    """
                    MATCH (c:Claim {id: $claim_id})
                    MATCH (target:Claim {id: $target_id})
                    CREATE (c)-[:DEPENDS_ON {semantics: $semantics}]->(target)
                    """,
                    {
                        "claim_id": claim_id,
                        "target_id": dep.target_id,
                        "semantics": dep.semantics.value,
                    },
                )

            for conflict in conflicts:
                cid = conflict["id"]
                reason = f"Contradictory claims for {subject}.{predicate} in {environment}"
                self.store.execute(
                    """
                    MATCH (c:Claim {id: $claim_id})
                    MATCH (other:Claim {id: $other_id})
                    SET other.status = 'disputed',
                        other.stale_reason = $reason,
                        c.stale_reason = $reason
                    CREATE (c)-[:CONTRADICTED_BY {reason: $reason}]->(other)
                    CREATE (other)-[:CONTRADICTED_BY {reason: $reason}]->(c)
                    """,
                    {"claim_id": claim_id, "other_id": cid, "reason": reason},
                )
                self._ensure_open_repair_task(
                    target_label="Claim",
                    target_id=cid,
                    reason=reason,
                    now=now,
                    task_id=_new_id("task"),
                )
            if conflicts:
                self._ensure_open_repair_task(
                    target_label="Claim",
                    target_id=claim_id,
                    reason=f"Contradictory claims for {subject}.{predicate} in {environment}",
                    now=now,
                    task_id=_new_id("task"),
                )

        return {
            "claim_id": claim_id,
            "status": initial_status,
            "conflicts": [row["id"] for row in conflicts],
        }

    def record_decision(
        self,
        *,
        decision_id: str,
        summary: str,
        used_claims: list[str],
        execution_status: str = DecisionStatus.PROPOSED.value,
        owner: str = "agent",
    ) -> dict[str, Any]:
        """Record an agent decision and explicit edges to the claims it relied upon."""
        now = _utc_now()
        with self.store.transaction():
            rows = self.store.query(
                """
                MATCH (c:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
                WHERE c.id IN $claim_ids
                RETURN c.id AS id, c.status AS status
                """,
                {"workspace_id": self.workspace_id, "claim_ids": used_claims},
            )
            found = {r["id"]: r["status"] for r in rows}
            missing = [cid for cid in used_claims if cid not in found]
            if missing:
                raise ValueError(f"Unknown claims referenced by decision: {missing}")

            needs_review = any(status != ClaimStatus.VERIFIED.value for status in found.values())
            integrity_status = (
                DecisionStatus.NEEDS_REVIEW.value if needs_review else ClaimStatus.VERIFIED.value
            )

            self.store.execute(
                """
                MATCH (w:Workspace {id: $workspace_id})
                CREATE (d:Decision {
                    id: $decision_id,
                    summary: $summary,
                    execution_status: $execution_status,
                    integrity_status: $integrity_status,
                    owner: $owner,
                    created_at: $now
                })
                CREATE (d)-[:BELONGS_TO]->(w)
                """,
                {
                    "workspace_id": self.workspace_id,
                    "decision_id": decision_id,
                    "summary": summary,
                    "execution_status": execution_status,
                    "integrity_status": integrity_status,
                    "owner": owner,
                    "now": now,
                },
            )
            for cid in used_claims:
                self.store.execute(
                    """
                    MATCH (d:Decision {id: $decision_id})
                    MATCH (c:Claim {id: $claim_id})
                    CREATE (d)-[:USED_CONTEXT {historical: false}]->(c)
                    """,
                    {"decision_id": decision_id, "claim_id": cid},
                )
        return {"decision_id": decision_id, "integrity_status": integrity_status}

    def analyze_impact(self, source_id: str) -> ImpactReport:
        """Trace blast radius from a source across dependency and decision graphs."""
        src = self.store.single(
            """
            MATCH (s:Source {id: $source_id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN s.active_revision_id AS active_rev_id
            """,
            {"source_id": source_id, "workspace_id": self.workspace_id},
        )
        if not src:
            raise ValueError(f"Unknown source '{source_id}' in workspace '{self.workspace_id}'.")

        active_rev_id = src["active_rev_id"]
        root_rows = self.store.query(
            """
            MATCH (s:Source {id: $source_id})-[:HAS_REVISION]->(r:SourceRevision)
            MATCH (c:Claim)-[:SUPPORTED_BY]->(:Evidence)-[:DERIVED_FROM]->(r)
            WHERE NOT c.status IN ['superseded', 'archived']
            RETURN DISTINCT c.id AS claim_id,
                            c.status AS status,
                            r.id AS rev_id
            """,
            {"source_id": source_id},
        )

        affected_claims: dict[str, ImpactPath] = {}
        flagged_decisions: dict[str, ImpactPath] = {}
        unaffected_refs: dict[str, ImpactPath] = {}

        for root in root_rows:
            root_id = root["claim_id"]
            is_stale_root = root["rev_id"] != active_rev_id or root["status"] != ClaimStatus.VERIFIED.value
            disposition = "needs_revalidation" if is_stale_root else "healthy_baseline"
            affected_claims[root_id] = ImpactPath(
                target_id=root_id,
                target_kind="claim",
                target_status=root["status"],
                disposition=disposition,
                path_ids=[source_id, root_id],
                edge_chain=["SUPPORTED_BY"],
                depth=0,
            )

            down_rows = self.store.query(
                """
                MATCH p = (down:Claim)-[:DEPENDS_ON*1..8]->(root:Claim {id: $root_id})
                WHERE NOT down.status IN ['superseded', 'archived']
                RETURN down.id AS target_id,
                       down.status AS target_status,
                       [n IN nodes(p) | n.id] AS node_ids,
                       [r IN relationships(p) | coalesce(r.semantics, 'requires')] AS sems,
                       length(p) AS depth
                ORDER BY depth ASC
                """,
                {"root_id": root_id},
            )
            for row in down_rows:
                tid = row["target_id"]
                sems: list[str] = row["sems"]
                path_ids = [source_id, *reversed(row["node_ids"])]
                edge_chain = ["SUPPORTED_BY", *reversed(sems)]
                if DependencySemantics.REFERENCES.value in sems:
                    unaffected_refs.setdefault(
                        tid,
                        ImpactPath(
                            target_id=tid,
                            target_kind="claim",
                            target_status=row["target_status"],
                            disposition="unaffected_reference",
                            path_ids=path_ids,
                            edge_chain=edge_chain,
                            depth=int(row["depth"]),
                        ),
                    )
                else:
                    affected_claims.setdefault(
                        tid,
                        ImpactPath(
                            target_id=tid,
                            target_kind="claim",
                            target_status=row["target_status"],
                            disposition=(
                                "needs_revalidation"
                                if row["target_status"] != ClaimStatus.VERIFIED.value
                                else "would_impact"
                            ),
                            path_ids=path_ids,
                            edge_chain=edge_chain,
                            depth=int(row["depth"]),
                        ),
                    )

            dec_rows = self.store.query(
                """
                MATCH p = (d:Decision)-[u:USED_CONTEXT]->(c:Claim)-[:DEPENDS_ON*0..8]->(root:Claim {id: $root_id})
                WHERE coalesce(u.historical, false) = false
                  AND ALL(r IN relationships(p)[1..] WHERE coalesce(r.semantics, 'requires') <> 'references')
                RETURN d.id AS decision_id,
                       d.integrity_status AS integrity_status,
                       d.execution_status AS execution_status,
                       [n IN nodes(p) | n.id] AS node_ids,
                       [r IN relationships(p) | CASE WHEN type(r) = 'USED_CONTEXT' THEN 'used_context' ELSE coalesce(r.semantics, 'requires') END] AS sems,
                       length(p) AS depth
                ORDER BY depth ASC
                """,
                {"root_id": root_id},
            )
            for row in dec_rows:
                did = row["decision_id"]
                flagged_decisions.setdefault(
                    did,
                    ImpactPath(
                        target_id=did,
                        target_kind=f"decision ({row['execution_status']})",
                        target_status=row["integrity_status"],
                        disposition=(
                            "needs_review"
                            if row["integrity_status"] == DecisionStatus.NEEDS_REVIEW.value
                            else "healthy_baseline"
                        ),
                        path_ids=[source_id, *reversed(row["node_ids"])],
                        edge_chain=["SUPPORTED_BY", *reversed(row["sems"])],
                        depth=int(row["depth"]),
                    ),
                )

        return ImpactReport(
            source_id=source_id,
            active_revision_id=active_rev_id,
            affected_claims=list(affected_claims.values()),
            flagged_decisions=list(flagged_decisions.values()),
            unaffected_references=[
                ref for cid, ref in unaffected_refs.items() if cid not in affected_claims
            ],
        )

    def retrieve(
        self,
        query: str,
        *,
        policy: RetrievalPolicy | str = RetrievalPolicy.STRICT,
        environment: str | None = None,
    ) -> RetrievalResult:
        """Retrieve context claims matching `query` while enforcing integrity policy."""
        pol = RetrievalPolicy(policy)
        rows = self.store.query(
            """
            MATCH (c:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            WHERE NOT c.status IN ['superseded', 'archived']
              AND ($env IS NULL OR c.environment = $env)
              AND (
                toLower(c.statement) CONTAINS toLower($q)
                OR toLower(c.subject) CONTAINS toLower($q)
                OR toLower(c.object_value) CONTAINS toLower($q)
              )
            OPTIONAL MATCH (c)-[:SUPPORTED_BY]->(e:Evidence)
            RETURN c.id AS claim_id,
                   c.statement AS statement,
                   c.subject AS subject,
                   c.predicate AS predicate,
                   c.object_value AS object_value,
                   c.environment AS environment,
                   c.status AS status,
                   c.revision AS revision,
                   c.stale_reason AS stale_reason,
                   collect(DISTINCT e.source_id) AS evidence_sources
            ORDER BY c.id ASC
            """,
            {"workspace_id": self.workspace_id, "q": query, "env": environment},
        )

        items: list[RetrievedItem] = []
        blocked: list[BlockedItem] = []

        for row in rows:
            status = row["status"]
            reason = row["stale_reason"] or f"Claim integrity state is '{status}'"
            if pol == RetrievalPolicy.STRICT and status != ClaimStatus.VERIFIED.value:
                blocked.append(
                    BlockedItem(
                        claim_id=row["claim_id"],
                        statement=row["statement"],
                        status=status,
                        reason=reason,
                    )
                )
                continue

            warning = reason if status != ClaimStatus.VERIFIED.value else None
            items.append(
                RetrievedItem(
                    claim_id=row["claim_id"],
                    statement=row["statement"],
                    subject=row["subject"],
                    predicate=row["predicate"],
                    object_value=row["object_value"],
                    environment=row["environment"],
                    status=status,
                    revision=int(row["revision"]),
                    warning=warning,
                    evidence_sources=[src for src in row["evidence_sources"] if src],
                )
            )

        return RetrievalResult(query=query, policy=pol.value, items=items, blocked=blocked)

    def inspect(self, target_id: str) -> dict[str, Any]:
        """Inspect a claim or decision with its provenance, dependencies, and repair tasks."""
        claim = self.store.single(
            """
            MATCH (c:Claim {id: $id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN c.id AS id, c.kind AS kind, c.subject AS subject, c.predicate AS predicate,
                   c.object_value AS object_value, c.statement AS statement,
                   c.environment AS environment, c.status AS status, c.revision AS revision,
                   c.stale_reason AS stale_reason, c.observed_at AS observed_at,
                   c.verified_at AS verified_at
            """,
            {"id": target_id, "workspace_id": self.workspace_id},
        )
        if claim:
            evidence = self.store.query(
                """
                MATCH (c:Claim {id: $id})-[:SUPPORTED_BY]->(e:Evidence)-[:DERIVED_FROM]->(r:SourceRevision)
                MATCH (s:Source)-[:HAS_REVISION]->(r)
                RETURN e.id AS evidence_id, s.id AS source_id, r.id AS revision_id,
                       r.revision_number AS revision_number,
                       (s.active_revision_id = r.id) AS is_current_revision
                """,
                {"id": target_id},
            )
            upstream = self.store.query(
                """
                MATCH (c:Claim {id: $id})-[r:DEPENDS_ON]->(up:Claim)
                RETURN up.id AS id, up.status AS status, r.semantics AS semantics, up.statement AS statement
                """,
                {"id": target_id},
            )
            downstream = self.store.query(
                """
                MATCH (down:Claim)-[r:DEPENDS_ON]->(c:Claim {id: $id})
                RETURN down.id AS id, down.status AS status, r.semantics AS semantics, down.statement AS statement
                """,
                {"id": target_id},
            )
            decisions = self.store.query(
                """
                MATCH (d:Decision)-[u:USED_CONTEXT]->(c:Claim {id: $id})
                WHERE coalesce(u.historical, false) = false
                RETURN d.id AS id, d.summary AS summary, d.execution_status AS execution_status,
                       d.integrity_status AS integrity_status
                """,
                {"id": target_id},
            )
            tasks = self.store.query(
                """
                MATCH (t:RepairTask)-[:FOR_TARGET]->(c:Claim {id: $id})
                RETURN t.id AS id, t.status AS status, t.reason AS reason, t.created_at AS created_at
                """,
                {"id": target_id},
            )
            return {
                "kind": "claim",
                "record": claim,
                "evidence": evidence,
                "upstream_dependencies": upstream,
                "downstream_dependents": downstream,
                "used_by_decisions": decisions,
                "repair_tasks": tasks,
            }

        decision = self.store.single(
            """
            MATCH (d:Decision {id: $id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN d.id AS id, d.summary AS summary, d.execution_status AS execution_status,
                   d.integrity_status AS integrity_status, d.owner AS owner, d.created_at AS created_at
            """,
            {"id": target_id, "workspace_id": self.workspace_id},
        )
        if decision:
            inputs = self.store.query(
                """
                MATCH (d:Decision {id: $id})-[u:USED_CONTEXT]->(c:Claim)
                RETURN c.id AS claim_id, c.status AS status, c.statement AS statement,
                       coalesce(u.historical, false) AS historical
                """,
                {"id": target_id},
            )
            tasks = self.store.query(
                """
                MATCH (t:RepairTask)-[:FOR_TARGET]->(d:Decision {id: $id})
                RETURN t.id AS id, t.status AS status, t.reason AS reason, t.created_at AS created_at
                """,
                {"id": target_id},
            )
            return {
                "kind": "decision",
                "record": decision,
                "used_context": inputs,
                "repair_tasks": tasks,
            }

        raise ValueError(f"No claim or decision '{target_id}' found in workspace '{self.workspace_id}'.")

    def repair(
        self,
        *,
        claim_id: str,
        new_statement: str,
        new_object_value: str,
        source_id: str,
        new_claim_id: str | None = None,
        resolution_note: str = "",
    ) -> RepairResult:
        """Create a verified revision superseding an affected claim while preserving history."""
        now = _utc_now()
        old = self.store.single(
            """
            MATCH (c:Claim {id: $claim_id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN c.id AS id, c.kind AS kind, c.subject AS subject, c.predicate AS predicate,
                   c.environment AS environment, c.revision AS revision,
                   c.verification_policy AS policy
            """,
            {"claim_id": claim_id, "workspace_id": self.workspace_id},
        )
        if not old:
            raise ValueError(f"Unknown claim '{claim_id}' in workspace '{self.workspace_id}'.")

        src = self.store.single(
            """
            MATCH (s:Source {id: $source_id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN s.active_revision_id AS active_rev_id
            """,
            {"source_id": source_id, "workspace_id": self.workspace_id},
        )
        if not src or not src["active_rev_id"]:
            raise ValueError(f"Unknown source '{source_id}' in workspace '{self.workspace_id}'.")

        next_rev = int(old["revision"]) + 1
        base_id = claim_id.split("_v", 1)[0]
        target_id = new_claim_id or f"{base_id}_v{next_rev}"
        rev_id = src["active_rev_id"]
        evidence_id = f"ev_{target_id}_{rev_id}"

        with self.store.transaction():
            self.store.execute(
                """
                MATCH (w:Workspace {id: $workspace_id})
                MATCH (old:Claim {id: $old_id})
                MATCH (r:SourceRevision {id: $rev_id})
                SET old.status = 'superseded',
                    old.valid_to = $now,
                    old.updated_at = $now
                CREATE (new_c:Claim {
                    id: $new_id,
                    kind: $kind,
                    subject: $subject,
                    predicate: $predicate,
                    object_value: $object_value,
                    statement: $statement,
                    environment: $environment,
                    status: 'verified',
                    revision: $next_rev,
                    verification_policy: $policy,
                    observed_at: $now,
                    verified_at: $now,
                    valid_from: $now,
                    resolution_note: $note
                })
                CREATE (ev:Evidence {
                    id: $evidence_id,
                    source_id: $source_id,
                    revision_id: $rev_id,
                    recorded_at: $now
                })
                CREATE (new_c)-[:BELONGS_TO]->(w)
                CREATE (new_c)-[:SUPERSEDES]->(old)
                CREATE (new_c)-[:SUPPORTED_BY]->(ev)
                CREATE (ev)-[:DERIVED_FROM]->(r)
                """,
                {
                    "workspace_id": self.workspace_id,
                    "old_id": claim_id,
                    "new_id": target_id,
                    "rev_id": rev_id,
                    "kind": old["kind"],
                    "subject": old["subject"],
                    "predicate": old["predicate"],
                    "object_value": new_object_value,
                    "statement": new_statement,
                    "environment": old["environment"],
                    "next_rev": next_rev,
                    "policy": old["policy"],
                    "now": now,
                    "note": resolution_note,
                    "evidence_id": evidence_id,
                    "source_id": source_id,
                },
            )

            # Resolve open repair tasks for the superseded claim (and any resolved conflict partners if cleared).
            task_res = self.store.single(
                """
                MATCH (t:RepairTask)-[:FOR_TARGET]->(old:Claim {id: $old_id})
                WHERE t.status = 'open'
                SET t.status = 'resolved',
                    t.resolved_at = $now,
                    t.resolution_note = $note
                RETURN count(t) AS resolved_count
                """,
                {"old_id": claim_id, "now": now, "note": resolution_note or f"Superseded by {target_id}"},
            )
            resolved_count = int(task_res["resolved_count"]) if task_res else 0

            # Rewire active downstream dependencies onto the replacement claim while leaving them for reassessment.
            self.store.execute(
                """
                MATCH (down:Claim)-[r:DEPENDS_ON]->(old:Claim {id: $old_id})
                MATCH (new_c:Claim {id: $new_id})
                WHERE NOT down.status IN ['superseded', 'archived']
                CREATE (down)-[:DEPENDS_ON {semantics: r.semantics}]->(new_c)
                """,
                {"old_id": claim_id, "new_id": target_id},
            )
            self.store.execute(
                """
                MATCH (d:Decision)-[u:USED_CONTEXT]->(old:Claim {id: $old_id})
                MATCH (new_c:Claim {id: $new_id})
                WHERE coalesce(u.historical, false) = false
                SET u.historical = true
                CREATE (d)-[:USED_CONTEXT {historical: false}]->(new_c)
                """,
                {"old_id": claim_id, "new_id": target_id},
            )

            downstream_pending = [
                row["id"]
                for row in self.store.query(
                    """
                    MATCH (down:Claim)-[r:DEPENDS_ON]->(new_c:Claim {id: $new_id})
                    WHERE down.status IN ['stale', 'disputed', 'unverified']
                      AND coalesce(r.semantics, 'requires') <> 'references'
                    RETURN DISTINCT down.id AS id
                    """,
                    {"new_id": target_id},
                )
            ]

            restored_decisions = self._reconcile_decisions(now=now)

        return RepairResult(
            old_claim_id=claim_id,
            new_claim_id=target_id,
            new_revision=next_rev,
            resolved_tasks=resolved_count,
            downstream_pending_claims=sorted(downstream_pending),
            restored_decisions=sorted(restored_decisions),
        )

    def _reconcile_decisions(self, *, now: str) -> list[str]:
        rows = self.store.query(
            """
            MATCH (d:Decision {integrity_status: 'needs_review'})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            OPTIONAL MATCH (d)-[u:USED_CONTEXT]->(bad:Claim)
            WHERE coalesce(u.historical, false) = false AND bad.status <> 'verified'
            WITH d, count(bad) AS non_verified_count
            WHERE non_verified_count = 0
            RETURN d.id AS id
            """,
            {"workspace_id": self.workspace_id},
        )
        restored: list[str] = []
        for row in rows:
            did = row["id"]
            self.store.execute(
                """
                MATCH (d:Decision {id: $did})
                SET d.integrity_status = 'verified',
                    d.updated_at = $now
                WITH d
                OPTIONAL MATCH (t:RepairTask)-[:FOR_TARGET]->(d)
                WHERE t.status = 'open'
                SET t.status = 'resolved',
                    t.resolved_at = $now
                """,
                {"did": did, "now": now},
            )
            restored.append(did)
        return restored

    def health(self) -> WorkspaceHealth:
        """Return workspace integrity summary counts across sources, claims, and decisions."""
        src_row = self.store.single(
            """
            MATCH (s:Source)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN count(s) AS n
            """,
            {"workspace_id": self.workspace_id},
        )
        status_rows = self.store.query(
            """
            MATCH (c:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            WHERE c.status <> 'superseded' AND c.status <> 'archived'
            RETURN c.status AS status, count(c) AS n
            """,
            {"workspace_id": self.workspace_id},
        )
        task_row = self.store.single(
            """
            MATCH (t:RepairTask {status: 'open'})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN count(t) AS n
            """,
            {"workspace_id": self.workspace_id},
        )
        dec_rows = self.store.query(
            """
            MATCH (d:Decision)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN d.integrity_status AS status, count(d) AS n
            """,
            {"workspace_id": self.workspace_id},
        )

        status_counts = {row["status"]: int(row["n"]) for row in status_rows}
        total_claims = sum(status_counts.values())
        total_decisions = sum(int(row["n"]) for row in dec_rows)
        decisions_needing_review = sum(
            int(row["n"])
            for row in dec_rows
            if row["status"] == DecisionStatus.NEEDS_REVIEW.value
        )

        return WorkspaceHealth(
            workspace_id=self.workspace_id,
            database_path=self.store.database,
            total_sources=int(src_row["n"]) if src_row else 0,
            total_claims=total_claims,
            status_counts=status_counts,
            open_repair_tasks=int(task_row["n"]) if task_row else 0,
            decisions_needing_review=decisions_needing_review,
            total_decisions=total_decisions,
        )
