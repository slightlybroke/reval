"""Core context integrity engine built over Relate."""

from __future__ import annotations

import difflib
import hashlib
import json
import re
from collections import deque
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from reval.assurance import AssuranceReport, run_assurance_diagnostics
from reval.discovery import (
    ContextExtractor,
    DiscoveredCandidate,
    DiscoveryReport,
    ProposedDependency,
    collect_discovery_targets,
    extract_candidates_from_text,
    resolve_target_file,
)
from reval.graph import RelateStore
from reval.models import (
    PROPAGATING_SEMANTICS,
    AuthorityLevel,
    BlockedItem,
    ClaimStatus,
    DecisionIntegrityStatus,
    DecisionRemediationResult,
    DecisionStatus,
    DependencySemantics,
    DependencySpec,
    DisputeResolutionResult,
    FreshnessState,
    GraphSnapshot,
    HistoricalMode,
    ImpactPath,
    ImpactReport,
    RepairResult,
    RetrievalPolicy,
    RetrievalResult,
    RetrievedItem,
    SourceUpdateResult,
    WorkspaceHealth,
)

_MD_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_YAML_KEY_RE = re.compile(r"^([A-Za-z0-9_.-]+)\s*:\s*(.*)$")


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def normalize_utc(ts: str | None) -> str:
    """Normalize an ISO-8601 timestamp to canonical UTC ISO-8601 format."""
    if ts is None:
        return _utc_now()
    cleaned = ts.strip()
    if cleaned.endswith("Z"):
        cleaned = f"{cleaned[:-1]}+00:00"
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat()


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:10]}"


def extract_sections(content: str) -> dict[str, str]:
    """Deterministically hash Markdown headings and top-level YAML keys for granular diffing."""
    sections: dict[str, str] = {}
    current_heading: str | None = None
    buffer: list[str] = []

    def _flush() -> None:
        if current_heading is not None:
            sections[current_heading] = _sha256("\n".join(buffer).strip())

    for line in content.splitlines():
        md_match = _MD_HEADING_RE.match(line)
        if md_match:
            _flush()
            current_heading = md_match.group(2).strip()
            buffer = [line.strip()]
            continue
        if current_heading is not None:
            buffer.append(line)
        else:
            yaml_match = _YAML_KEY_RE.match(line)
            if yaml_match:
                key = yaml_match.group(1).strip()
                sections[key] = _sha256(line.strip())
    _flush()
    return sections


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
            ON CREATE SET w.created_at = $now, w.transition_seq = 0, w.schema_version = 2
            ON MATCH SET w.transition_seq = coalesce(w.transition_seq, 0)
            """,
            {"workspace_id": self.workspace_id, "now": _utc_now()},
        )

    def _next_transition_seq(self) -> int:
        row = self.store.single(
            """
            MATCH (w:Workspace {id: $workspace_id})
            SET w.transition_seq = coalesce(w.transition_seq, 0) + 1
            RETURN w.transition_seq AS seq
            """,
            {"workspace_id": self.workspace_id},
        )
        return int(row["seq"]) if row else 1

    def _append_transition(
        self,
        claim_id: str,
        *,
        from_status: str | None,
        to_status: str,
        freshness_state: str,
        reason: str,
        actor: str,
        revision: int,
        effective_at: str,
        recorded_at: str,
    ) -> str:
        seq = self._next_transition_seq()
        st_id = f"st_{claim_id}_{seq}"
        self.store.execute(
            """
            MATCH (c:Claim {id: $claim_id})
            CREATE (st:StateTransition {
                id: $st_id,
                claim_id: $claim_id,
                from_status: $from_status,
                to_status: $to_status,
                freshness_state: $freshness_state,
                reason: $reason,
                actor: $actor,
                revision: $revision,
                effective_at: $effective_at,
                recorded_at: $recorded_at,
                seq: $seq
            })
            CREATE (c)-[:HAS_TRANSITION]->(st)
            """,
            {
                "claim_id": claim_id,
                "st_id": st_id,
                "from_status": from_status,
                "to_status": to_status,
                "freshness_state": freshness_state,
                "reason": reason,
                "actor": actor,
                "revision": revision,
                "effective_at": effective_at,
                "recorded_at": recorded_at,
                "seq": seq,
            },
        )
        return st_id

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
        now = normalize_utc(observed_at)
        digest = _sha256(content)
        existing = self.store.single(
            """
            MATCH (s:Source {id: $source_id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            OPTIONAL MATCH (s)-[:HAS_REVISION]->(r:SourceRevision {id: s.active_revision_id})
            RETURN s.latest_revision AS latest_rev,
                   s.active_revision_id AS active_rev_id,
                   coalesce(s.status, 'available') AS source_status,
                   r.content_hash AS active_hash,
                   r.content AS active_content
            """,
            {"source_id": source_id, "workspace_id": self.workspace_id},
        )

        if existing and existing["active_hash"] == digest:
            if existing["source_status"] == "unavailable":
                with self.store.transaction():
                    self.store.execute(
                        """
                        MATCH (s:Source {id: $source_id})
                        SET s.status = 'available', s.unavailable_reason = null, s.updated_at = $now
                        """,
                        {"source_id": source_id, "now": now},
                    )
            return SourceUpdateResult(
                source_id=source_id,
                revision_id=existing["active_rev_id"],
                revision_number=int(existing["latest_rev"]),
                changed=False,
                analysis_mode="no_change",
            )

        prev_rev_id = existing["active_rev_id"] if existing else None
        prev_content = existing["active_content"] if existing else ""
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
                    s.status = 'available',
                    s.created_at = $now,
                    s.latest_revision = $rev_num,
                    s.active_revision_id = $rev_id
                ON MATCH SET
                    s.uri = $uri,
                    s.title = coalesce($title, s.title),
                    s.status = 'available',
                    s.unavailable_reason = null,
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
                    analysis_mode="initial_registration",
                )

            return self._propagate_source_invalidation(
                source_id=source_id,
                old_revision_id=prev_rev_id,
                new_revision_id=rev_id,
                old_content=prev_content or "",
                new_content=content,
                now=now,
            )

    def mark_source_unavailable(
        self,
        source_id: str,
        *,
        reason: str = "Source file missing or unreachable",
        observed_at: str | None = None,
    ) -> SourceUpdateResult:
        """Flag source unavailability conservatively without declaring claims false."""
        now = normalize_utc(observed_at)
        existing = self.store.single(
            """
            MATCH (s:Source {id: $source_id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN s.active_revision_id AS active_rev_id,
                   s.latest_revision AS latest_rev,
                   coalesce(s.status, 'available') AS status
            """,
            {"source_id": source_id, "workspace_id": self.workspace_id},
        )
        if not existing:
            raise ValueError(f"Unknown source '{source_id}' in workspace '{self.workspace_id}'.")

        rev_id = existing["active_rev_id"]
        rev_num = int(existing["latest_rev"])

        with self.store.transaction():
            self.store.execute(
                """
                MATCH (s:Source {id: $source_id})
                SET s.status = 'unavailable',
                    s.unavailable_reason = $reason,
                    s.updated_at = $now
                """,
                {"source_id": source_id, "reason": reason, "now": now},
            )
            event_id = _new_id("inv")
            self.store.execute(
                """
                MATCH (r:SourceRevision {id: $rev_id})
                MATCH (w:Workspace {id: $workspace_id})
                CREATE (e:InvalidationEvent {
                    id: $event_id,
                    source_id: $source_id,
                    previous_revision_id: $rev_id,
                    new_revision_id: $rev_id,
                    kind: 'source_unavailable',
                    reason: $reason,
                    created_at: $now
                })
                CREATE (r)-[:TRIGGERED]->(e)
                CREATE (e)-[:BELONGS_TO]->(w)
                """,
                {
                    "event_id": event_id,
                    "source_id": source_id,
                    "rev_id": rev_id,
                    "workspace_id": self.workspace_id,
                    "reason": reason,
                    "now": now,
                },
            )

            direct_rows = self.store.query(
                """
                MATCH (c:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
                MATCH (c)-[:SUPPORTED_BY]->(:Evidence)-[:DERIVED_FROM|VERIFIED_AGAINST]->(r:SourceRevision {id: $rev_id})
                WHERE c.status IN ['verified', 'unverified', 'disputed', 'revalidating']
                RETURN DISTINCT c.id AS claim_id, c.status AS status, c.revision AS revision
                """,
                {"workspace_id": self.workspace_id, "rev_id": rev_id},
            )
            direct_ids = [r["claim_id"] for r in direct_rows]
            return self._run_invalidation_wave(
                direct_candidates=direct_rows,
                stale_reason_fn=lambda _: f"Supporting source '{source_id}' unavailable: {reason}",
                event_id=event_id,
                source_id=source_id,
                revision_id=rev_id,
                revision_number=rev_num,
                now=now,
                unaffected_source_claims=[],
                analysis_mode="source_unavailable",
                limitations=[
                    "Missing source cannot establish falsity; claims remain preserved as stale pending source restoration."
                ],
                direct_candidate_ids=direct_ids,
            )

    def _propagate_source_invalidation(
        self,
        *,
        source_id: str,
        old_revision_id: str,
        new_revision_id: str,
        old_content: str,
        new_content: str,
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
                kind: 'source_revision',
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
            MATCH (c)-[:SUPPORTED_BY]->(ev:Evidence)-[:DERIVED_FROM|VERIFIED_AGAINST]->(old_r:SourceRevision {id: $old_rev_id})
            WHERE c.status IN ['verified', 'unverified', 'disputed', 'revalidating']
            RETURN c.id AS claim_id,
                   c.status AS status,
                   c.revision AS revision,
                   collect(DISTINCT ev.section_hint) AS section_hints
            """,
            {"workspace_id": self.workspace_id, "old_rev_id": old_revision_id},
        )

        old_sections = extract_sections(old_content)
        new_sections = extract_sections(new_content)
        used_granular = False
        stale_candidates: list[dict[str, Any]] = []
        unaffected_source_claims: list[str] = []

        for row in direct_rows:
            hints = [h for h in (row.get("section_hints") or []) if h]
            if hints and old_sections and new_sections:
                used_granular = True
                if all(
                    h in old_sections and h in new_sections and old_sections[h] == new_sections[h]
                    for h in hints
                ):
                    unaffected_source_claims.append(row["claim_id"])
                    continue
            stale_candidates.append(row)

        if unaffected_source_claims:
            # Batch re-point unchanged section evidence cleanly to the new revision
            self.store.execute(
                """
                MATCH (c:Claim)-[:SUPPORTED_BY]->(ev:Evidence)-[:DERIVED_FROM|VERIFIED_AGAINST]->(old_r:SourceRevision {id: $old_rev})
                MATCH (new_r:SourceRevision {id: $new_rev})
                WHERE c.id IN $cids
                MERGE (ev)-[:VERIFIED_AGAINST]->(new_r)
                """,
                {
                    "cids": unaffected_source_claims,
                    "old_rev": old_revision_id,
                    "new_rev": new_revision_id,
                },
            )

        limitations = [
            "Changed file hashes trigger conservative revalidation rather than assuming claims are false."
        ]
        if not used_granular:
            limitations.append(
                "No matching section_hint anchors were found; all source-backed claims were conservatively flagged stale."
            )

        return self._run_invalidation_wave(
            direct_candidates=stale_candidates,
            stale_reason_fn=lambda row: (
                f"Supporting section changed in '{source_id}' ({new_revision_id})"
                if any(h for h in (row.get("section_hints") or []) if h)
                else f"Supporting source '{source_id}' updated to {new_revision_id}"
            ),
            event_id=event_id,
            source_id=source_id,
            revision_id=new_revision_id,
            revision_number=int(new_revision_id.rsplit("_v", 1)[-1]),
            now=now,
            unaffected_source_claims=sorted(unaffected_source_claims),
            analysis_mode="granular_section" if used_granular else "conservative_full_source",
            limitations=limitations,
            direct_candidate_ids=[r["claim_id"] for r in stale_candidates],
        )

    def _run_invalidation_wave(
        self,
        *,
        direct_candidates: list[dict[str, Any]],
        stale_reason_fn: Any,
        event_id: str,
        source_id: str,
        revision_id: str,
        revision_number: int,
        now: str,
        unaffected_source_claims: list[str],
        analysis_mode: str,
        limitations: list[str],
        direct_candidate_ids: list[str],
    ) -> SourceUpdateResult:
        direct_stale: list[str] = []
        queue: deque[str] = deque()
        visited: set[str] = set()
        invalidated_set = set(direct_candidate_ids)

        for row in direct_candidates:
            cid = row["claim_id"]
            if self._has_alternative_verified_support(cid, invalidated_ids=invalidated_set):
                continue
            self._mark_claim_stale(
                cid,
                from_status=row.get("status") or ClaimStatus.VERIFIED.value,
                revision=int(row.get("revision") or 1),
                reason=stale_reason_fn(row),
                event_id=event_id,
                now=now,
            )
            direct_stale.append(cid)
            visited.add(cid)
            queue.append(cid)

        cascaded_stale, unaffected_refs = self._cascade_from_roots(
            initial_roots=list(visited),
            invalidated_set=invalidated_set | visited,
            event_id=event_id,
            now=now,
        )
        visited.update(cascaded_stale)

        flagged_decisions, remediation_decisions = self._flag_affected_decisions(
            affected_claim_ids=list(visited),
            event_id=event_id,
            now=now,
        )

        return SourceUpdateResult(
            source_id=source_id,
            revision_id=revision_id,
            revision_number=revision_number,
            changed=True,
            directly_stale_claims=sorted(direct_stale),
            cascaded_stale_claims=sorted(cascaded_stale),
            unaffected_reference_claims=sorted(unaffected_refs - visited),
            unaffected_source_claims=unaffected_source_claims,
            flagged_decisions=sorted(set(flagged_decisions) | set(remediation_decisions)),
            remediation_required_decisions=sorted(remediation_decisions),
            invalidation_event_id=event_id,
            analysis_mode=analysis_mode,
            limitations=limitations,
        )

    def _cascade_from_roots(
        self,
        *,
        initial_roots: list[str],
        invalidated_set: set[str],
        event_id: str,
        now: str,
    ) -> tuple[list[str], set[str]]:
        """Traverse propagating DEPENDS_ON edges breadth-first from root claims using indexed Claim lookup."""
        queue: deque[str] = deque(initial_roots)
        visited: set[str] = set(initial_roots)
        cascaded_stale: list[str] = []
        unaffected_refs: set[str] = set()

        while queue:
            upstream_id = queue.popleft()
            dependents = self.store.query(
                """
                MATCH (down:Claim)-[r:DEPENDS_ON]->(up:Claim {id: $upstream_id})
                WHERE NOT down.status IN ['superseded', 'archived', 'invalid']
                RETURN down.id AS claim_id,
                       down.status AS status,
                       down.revision AS revision,
                       r.semantics AS semantics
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
                    dep_id, invalidated_ids=visited | invalidated_set
                ):
                    continue
                if sem in PROPAGATING_SEMANTICS or sem == DependencySemantics.SUPPORTS.value:
                    self._mark_claim_stale(
                        dep_id,
                        from_status=dep.get("status") or ClaimStatus.VERIFIED.value,
                        revision=int(dep.get("revision") or 1),
                        reason=f"Upstream dependency '{upstream_id}' ({sem}) became stale",
                        event_id=event_id,
                        now=now,
                    )
                    cascaded_stale.append(dep_id)
                    visited.add(dep_id)
                    queue.append(dep_id)

        return cascaded_stale, unaffected_refs

    def _has_alternative_verified_support(self, claim_id: str, *, invalidated_ids: set[str]) -> bool:
        """Check whether a claim still has active verified evidence or supports edges."""
        ev_rows = self.store.query(
            """
            MATCH (c:Claim {id: $claim_id})-[:SUPPORTED_BY]->(ev:Evidence)-[:DERIVED_FROM]->(r:SourceRevision)
            MATCH (s:Source)-[:HAS_REVISION]->(r)
            WHERE coalesce(s.status, 'available') = 'available'
              AND (s.active_revision_id = r.id OR EXISTS { MATCH (ev)-[:VERIFIED_AGAINST]->(ar:SourceRevision {id: s.active_revision_id}) })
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

    def _mark_claim_stale(
        self,
        claim_id: str,
        *,
        from_status: str,
        revision: int,
        reason: str,
        event_id: str,
        now: str,
    ) -> None:
        task_id = _new_id("task")
        st_uid = uuid4().hex[:8]
        if event_id.startswith("res_"):
            cypher = """
            MATCH (c:Claim {id: $claim_id})
            MATCH (w:Workspace {id: $workspace_id})
            MATCH (e:ResolutionEvent {id: $event_id})
            SET c.status = 'stale',
                c.freshness_state = 'stale',
                c.stale_reason = $reason,
                c.updated_at = $now,
                w.transition_seq = coalesce(w.transition_seq, 0) + 1
            MERGE (e)-[:AFFECTS]->(c)
            CREATE (st:StateTransition {
                id: 'st_' + $claim_id + '_' + toString(w.transition_seq) + '_' + $st_uid,
                claim_id: $claim_id,
                from_status: $from_status,
                to_status: 'stale',
                freshness_state: 'stale',
                reason: $reason,
                actor: 'reval-engine',
                revision: $revision,
                effective_at: $now,
                recorded_at: $now,
                seq: w.transition_seq
            })
            CREATE (c)-[:HAS_TRANSITION]->(st)
            """
        else:
            cypher = """
            MATCH (c:Claim {id: $claim_id})
            MATCH (w:Workspace {id: $workspace_id})
            MATCH (e:InvalidationEvent {id: $event_id})
            SET c.status = 'stale',
                c.freshness_state = 'stale',
                c.stale_reason = $reason,
                c.updated_at = $now,
                w.transition_seq = coalesce(w.transition_seq, 0) + 1
            MERGE (e)-[:AFFECTS]->(c)
            CREATE (st:StateTransition {
                id: 'st_' + $claim_id + '_' + toString(w.transition_seq) + '_' + $st_uid,
                claim_id: $claim_id,
                from_status: $from_status,
                to_status: 'stale',
                freshness_state: 'stale',
                reason: $reason,
                actor: 'reval-engine',
                revision: $revision,
                effective_at: $now,
                recorded_at: $now,
                seq: w.transition_seq
            })
            CREATE (c)-[:HAS_TRANSITION]->(st)
            """
        self.store.execute(
            cypher,
            {
                "claim_id": claim_id,
                "workspace_id": self.workspace_id,
                "event_id": event_id,
                "from_status": from_status,
                "revision": revision,
                "reason": reason,
                "now": now,
                "st_uid": st_uid,
            },
        )
        self._ensure_open_repair_task(
            target_label="Claim", target_id=claim_id, reason=reason, now=now, task_id=task_id, task_kind="revalidation"
        )

    def _ensure_open_repair_task(
        self,
        *,
        target_label: str,
        target_id: str,
        reason: str,
        now: str,
        task_id: str,
        task_kind: str = "revalidation",
    ) -> None:
        if target_label == "Claim":
            check_cypher = """
            MATCH (t:RepairTask {status: 'open'})-[:FOR_TARGET]->(n:Claim {id: $target_id})
            RETURN t.id AS id
            """
            create_cypher = """
            MATCH (n:Claim {id: $target_id})
            MATCH (w:Workspace {id: $workspace_id})
            CREATE (t:RepairTask {
                id: $task_id,
                target_id: $target_id,
                target_kind: $target_kind,
                task_kind: $task_kind,
                status: 'open',
                reason: $reason,
                created_at: $now
            })
            CREATE (t)-[:FOR_TARGET]->(n)
            CREATE (t)-[:BELONGS_TO]->(w)
            """
        elif target_label == "Decision":
            check_cypher = """
            MATCH (t:RepairTask {status: 'open'})-[:FOR_TARGET]->(n:Decision {id: $target_id})
            RETURN t.id AS id
            """
            create_cypher = """
            MATCH (n:Decision {id: $target_id})
            MATCH (w:Workspace {id: $workspace_id})
            CREATE (t:RepairTask {
                id: $task_id,
                target_id: $target_id,
                target_kind: $target_kind,
                task_kind: $task_kind,
                status: 'open',
                reason: $reason,
                created_at: $now
            })
            CREATE (t)-[:FOR_TARGET]->(n)
            CREATE (t)-[:BELONGS_TO]->(w)
            """
        else:
            raise ValueError(f"Unsupported repair target label: {target_label}")

        existing = self.store.single(check_cypher, {"target_id": target_id})
        if existing:
            return
        self.store.execute(
            create_cypher,
            {
                "target_id": target_id,
                "target_kind": target_label.lower(),
                "task_kind": task_kind,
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
    ) -> tuple[list[str], list[str]]:
        if not affected_claim_ids:
            return [], []
        rows = self.store.query(
            """
            MATCH (d:Decision)-[u:USED_CONTEXT]->(c:Claim)
            WHERE c.id IN $claim_ids AND coalesce(u.historical, false) = false
            RETURN DISTINCT d.id AS decision_id,
                            coalesce(d.execution_status, 'proposed') AS execution_status
            """,
            {"claim_ids": affected_claim_ids},
        )
        review_flagged: list[str] = []
        remediation_flagged: list[str] = []
        for row in rows:
            did = row["decision_id"]
            exec_status = row["execution_status"]
            if exec_status == DecisionStatus.EXECUTED.value:
                integrity_status = DecisionIntegrityStatus.REMEDIATION_REQUIRED.value
                task_kind = "remediation"
                reason = "Executed decision relied on context that became stale; remediation required"
                remediation_flagged.append(did)
            else:
                integrity_status = DecisionIntegrityStatus.NEEDS_REVIEW.value
                task_kind = "decision_review"
                reason = "Proposed/pending decision relies on stale context"
                review_flagged.append(did)

            if event_id.startswith("res_"):
                flag_cypher = """
                MATCH (d:Decision {id: $did})
                MATCH (e:ResolutionEvent {id: $event_id})
                SET d.integrity_status = $status,
                    d.updated_at = $now
                MERGE (e)-[:AFFECTS]->(d)
                """
            else:
                flag_cypher = """
                MATCH (d:Decision {id: $did})
                MATCH (e:InvalidationEvent {id: $event_id})
                SET d.integrity_status = $status,
                    d.updated_at = $now
                MERGE (e)-[:AFFECTS]->(d)
                """
            self.store.execute(
                flag_cypher,
                {
                    "did": did,
                    "event_id": event_id,
                    "status": integrity_status,
                    "now": now,
                },
            )
            self._ensure_open_repair_task(
                target_label="Decision",
                target_id=did,
                reason=reason,
                now=now,
                task_id=_new_id("task"),
                task_kind=task_kind,
            )
        return review_flagged, remediation_flagged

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
        valid_from: str | None = None,
        recorded_at: str | None = None,
        confidence: float | None = None,
        authority: AuthorityLevel | str = AuthorityLevel.SECONDARY,
        section_hint: str | None = None,
        required_evidence: int = 1,
    ) -> dict[str, Any]:
        """Register a structured context claim linked to active source evidence."""
        obs_ts = normalize_utc(observed_at)
        val_ts = normalize_utc(valid_from or obs_ts)
        rec_ts = normalize_utc(recorded_at or obs_ts)
        auth_val = AuthorityLevel(authority).value

        if confidence is not None and not (0.0 <= confidence <= 1.0):
            raise ValueError("confidence must be between 0.0 and 1.0")
        if required_evidence < 1:
            raise ValueError("required_evidence must be at least 1")

        source_row = self.store.single(
            """
            MATCH (s:Source {id: $source_id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN s.active_revision_id AS active_rev_id, coalesce(s.status, 'available') AS status
            """,
            {"source_id": source_id, "workspace_id": self.workspace_id},
        )
        if not source_row or not source_row["active_rev_id"]:
            raise ValueError(f"Unknown source '{source_id}' in workspace '{self.workspace_id}'.")
        if source_row["status"] != "available":
            raise ValueError(
                f"Source '{source_id}' is marked '{source_row['status']}' and cannot corroborate new claims."
            )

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
                RETURN other.id AS id, other.status AS status, other.revision AS revision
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
            if conflicts:
                initial_status = ClaimStatus.DISPUTED.value
                freshness = FreshnessState.UNKNOWN.value
                eff_confidence = confidence if confidence is not None else 0.4
                verified_at = None
            elif required_evidence > 1:
                initial_status = ClaimStatus.UNVERIFIED.value
                freshness = FreshnessState.UNKNOWN.value
                eff_confidence = confidence if confidence is not None else 0.45
                verified_at = None
            else:
                initial_status = ClaimStatus.VERIFIED.value
                freshness = FreshnessState.FRESH.value
                eff_confidence = confidence if confidence is not None else 0.7
                verified_at = rec_ts

            cr_id = f"cr_{claim_id}_r1"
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
                    freshness_state: $freshness,
                    confidence: $confidence,
                    authority: $authority,
                    required_evidence: $required_evidence,
                    revision: 1,
                    verification_policy: $policy,
                    observed_at: $observed_at,
                    recorded_at: $recorded_at,
                    verified_at: $verified_at,
                    valid_from: $valid_from
                })
                CREATE (cr:ContextRevision {
                    id: $cr_id,
                    claim_id: $claim_id,
                    revision: 1,
                    subject: $subject,
                    predicate: $predicate,
                    object_value: $object_value,
                    statement: $statement,
                    environment: $environment,
                    authority: $authority,
                    confidence: $confidence,
                    valid_from: $valid_from,
                    observed_at: $observed_at,
                    recorded_at: $recorded_at
                })
                CREATE (e:Evidence {
                    id: $evidence_id,
                    source_id: $source_id,
                    revision_id: $rev_id,
                    section_hint: $section_hint,
                    recorded_at: $recorded_at
                })
                CREATE (c)-[:BELONGS_TO]->(w)
                CREATE (c)-[:HAS_REVISION]->(cr)
                CREATE (c)-[:SUPPORTED_BY]->(e)
                CREATE (e)-[:DERIVED_FROM]->(r)
                """,
                {
                    "workspace_id": self.workspace_id,
                    "rev_id": rev_id,
                    "claim_id": claim_id,
                    "cr_id": cr_id,
                    "kind": kind,
                    "subject": subject,
                    "predicate": predicate,
                    "object_value": object_value,
                    "statement": statement,
                    "environment": environment,
                    "status": initial_status,
                    "freshness": freshness,
                    "confidence": eff_confidence,
                    "authority": auth_val,
                    "required_evidence": required_evidence,
                    "policy": verification_policy,
                    "observed_at": obs_ts,
                    "recorded_at": rec_ts,
                    "verified_at": verified_at,
                    "valid_from": val_ts,
                    "evidence_id": evidence_id,
                    "source_id": source_id,
                    "section_hint": section_hint,
                },
            )

            self._append_transition(
                claim_id,
                from_status=None,
                to_status=initial_status,
                freshness_state=freshness,
                reason=(
                    f"Contradictory claims for {subject}.{predicate} in {environment}"
                    if conflicts
                    else (
                        "Insufficient corroborating evidence for verification policy"
                        if required_evidence > 1
                        else f"Registered against {rev_id}"
                    )
                ),
                actor="reval-engine",
                revision=1,
                effective_at=val_ts,
                recorded_at=rec_ts,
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
                prev_status = conflict["status"]
                prev_rev = int(conflict["revision"] or 1)
                reason = f"Contradictory claims for {subject}.{predicate} in {environment}"
                self.store.execute(
                    """
                    MATCH (c:Claim {id: $claim_id})
                    MATCH (other:Claim {id: $other_id})
                    SET other.status = 'disputed',
                        other.freshness_state = 'unknown',
                        other.stale_reason = $reason,
                        c.stale_reason = $reason
                    CREATE (c)-[:CONTRADICTED_BY {reason: $reason, resolved: false}]->(other)
                    CREATE (other)-[:CONTRADICTED_BY {reason: $reason, resolved: false}]->(c)
                    """,
                    {"claim_id": claim_id, "other_id": cid, "reason": reason},
                )
                if prev_status != ClaimStatus.DISPUTED.value:
                    self._append_transition(
                        cid,
                        from_status=prev_status,
                        to_status=ClaimStatus.DISPUTED.value,
                        freshness_state=FreshnessState.UNKNOWN.value,
                        reason=reason,
                        actor="reval-engine",
                        revision=prev_rev,
                        effective_at=val_ts,
                        recorded_at=rec_ts,
                    )
                self._ensure_open_repair_task(
                    target_label="Claim",
                    target_id=cid,
                    reason=reason,
                    now=rec_ts,
                    task_id=_new_id("task"),
                    task_kind="dispute",
                )
            if conflicts:
                self._ensure_open_repair_task(
                    target_label="Claim",
                    target_id=claim_id,
                    reason=f"Contradictory claims for {subject}.{predicate} in {environment}",
                    now=rec_ts,
                    task_id=_new_id("task"),
                    task_kind="dispute",
                )

        return {
            "claim_id": claim_id,
            "status": initial_status,
            "freshness_state": freshness,
            "confidence": eff_confidence,
            "authority": auth_val,
            "conflicts": [row["id"] for row in conflicts],
        }

    def record_decision(
        self,
        *,
        decision_id: str,
        summary: str,
        used_claims: list[str],
        execution_status: DecisionStatus | str = DecisionStatus.PROPOSED.value,
        owner: str = "agent",
    ) -> dict[str, Any]:
        """Record an agent decision and explicit edges to the claims it relied upon."""
        now = _utc_now()
        exec_val = DecisionStatus(execution_status).value
        used_claims = list(dict.fromkeys(used_claims))
        with self.store.transaction():
            rows = self.store.query(
                """
                MATCH (c:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
                WHERE c.id IN $claim_ids
                RETURN c.id AS id, c.status AS status, c.revision AS revision, c.statement AS statement
                """,
                {"workspace_id": self.workspace_id, "claim_ids": used_claims},
            )
            found = {r["id"]: r for r in rows}
            missing = [cid for cid in used_claims if cid not in found]
            if missing:
                raise ValueError(f"Unknown claims referenced by decision: {missing}")

            any_non_verified = any(
                r["status"] != ClaimStatus.VERIFIED.value for r in found.values()
            )
            if any_non_verified:
                integrity_status = (
                    DecisionIntegrityStatus.REMEDIATION_REQUIRED.value
                    if exec_val == DecisionStatus.EXECUTED.value
                    else DecisionIntegrityStatus.NEEDS_REVIEW.value
                )
            else:
                integrity_status = DecisionIntegrityStatus.VERIFIED.value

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
                    "execution_status": exec_val,
                    "integrity_status": integrity_status,
                    "owner": owner,
                    "now": now,
                },
            )
            for cid in used_claims:
                rec = found[cid]
                self.store.execute(
                    """
                    MATCH (d:Decision {id: $decision_id})
                    MATCH (c:Claim {id: $claim_id})
                    CREATE (d)-[:USED_CONTEXT {
                        historical: false,
                        recorded_status: $rec_status,
                        recorded_revision: $rec_rev
                    }]->(c)
                    """,
                    {
                        "decision_id": decision_id,
                        "claim_id": cid,
                        "rec_status": rec["status"],
                        "rec_rev": int(rec["revision"] or 1),
                    },
                )
            if any_non_verified:
                self._ensure_open_repair_task(
                    target_label="Decision",
                    target_id=decision_id,
                    reason="Decision recorded using unverified/stale context",
                    now=now,
                    task_id=_new_id("task"),
                    task_kind="remediation" if exec_val == DecisionStatus.EXECUTED.value else "decision_review",
                )
        return {
            "decision_id": decision_id,
            "execution_status": exec_val,
            "integrity_status": integrity_status,
        }

    def analyze_impact(self, source_id: str) -> ImpactReport:
        """Trace blast radius from a source across dependency and decision graphs."""
        src = self.store.single(
            """
            MATCH (s:Source {id: $source_id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN s.active_revision_id AS active_rev_id, coalesce(s.status, 'available') AS status
            """,
            {"source_id": source_id, "workspace_id": self.workspace_id},
        )
        if not src:
            raise ValueError(f"Unknown source '{source_id}' in workspace '{self.workspace_id}'.")

        active_rev_id = src["active_rev_id"]
        root_rows = self.store.query(
            """
            MATCH (s:Source {id: $source_id})-[:HAS_REVISION]->(r:SourceRevision)
            MATCH (c:Claim)-[:SUPPORTED_BY]->(:Evidence)-[:DERIVED_FROM|VERIFIED_AGAINST]->(r)
            WHERE NOT c.status IN ['superseded', 'archived']
            RETURN DISTINCT c.id AS claim_id,
                            c.status AS status,
                            collect(DISTINCT r.id) AS rev_ids
            """,
            {"source_id": source_id},
        )

        affected_claims: dict[str, ImpactPath] = {}
        flagged_decisions: dict[str, ImpactPath] = {}
        unaffected_refs: dict[str, ImpactPath] = {}

        for root in root_rows:
            root_id = root["claim_id"]
            rev_ids = root.get("rev_ids") or []
            is_stale_root = active_rev_id not in rev_ids or root["status"] != ClaimStatus.VERIFIED.value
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
                            row["integrity_status"]
                            if row["integrity_status"]
                            in {
                                DecisionIntegrityStatus.NEEDS_REVIEW.value,
                                DecisionIntegrityStatus.REMEDIATION_REQUIRED.value,
                            }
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
        as_of: str | None = None,
        historical_mode: HistoricalMode | str = HistoricalMode.KNOWN_AT,
    ) -> RetrievalResult:
        """Retrieve context claims matching `query` while enforcing integrity policy."""
        pol = RetrievalPolicy(policy)
        if pol == RetrievalPolicy.HISTORICAL:
            if not as_of:
                raise ValueError("as_of UTC ISO-8601 timestamp is required when policy='historical'.")
            return self._retrieve_historical(
                query=query,
                as_of=normalize_utc(as_of),
                historical_mode=HistoricalMode(historical_mode),
                environment=environment,
            )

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
                   coalesce(c.freshness_state, CASE WHEN c.status = 'verified' THEN 'fresh' WHEN c.status = 'stale' THEN 'stale' ELSE 'unknown' END) AS freshness_state,
                   coalesce(c.confidence, CASE WHEN c.status = 'verified' THEN 0.7 ELSE 0.4 END) AS confidence,
                   coalesce(c.authority, 'secondary') AS authority,
                   c.revision AS revision,
                   c.stale_reason AS stale_reason,
                   coalesce(c.valid_from, c.observed_at) AS valid_from,
                   c.valid_to AS valid_to,
                   c.observed_at AS observed_at,
                   coalesce(c.recorded_at, c.observed_at) AS recorded_at,
                   c.verified_at AS verified_at,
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
                        freshness_state=row["freshness_state"],
                        confidence=float(row["confidence"]),
                        authority=row["authority"],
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
                    freshness_state=row["freshness_state"],
                    confidence=float(row["confidence"]),
                    authority=row["authority"],
                    valid_from=row["valid_from"] or "",
                    valid_to=row["valid_to"],
                    observed_at=row["observed_at"] or "",
                    recorded_at=row["recorded_at"] or "",
                    verified_at=row["verified_at"],
                    warning=warning,
                    evidence_sources=[src for src in row["evidence_sources"] if src],
                )
            )

        return RetrievalResult(query=query, policy=pol.value, items=items, blocked=blocked)

    def _retrieve_historical(
        self,
        *,
        query: str,
        as_of: str,
        historical_mode: HistoricalMode,
        environment: str | None,
    ) -> RetrievalResult:
        """Reconstruct exact historical claim revisions and states as of `as_of`."""
        claims = self.store.query(
            """
            MATCH (c:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            WHERE ($env IS NULL OR c.environment = $env)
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
                   coalesce(c.freshness_state, 'unknown') AS freshness_state,
                   coalesce(c.confidence, 0.7) AS confidence,
                   coalesce(c.authority, 'secondary') AS authority,
                   c.revision AS revision,
                   c.stale_reason AS stale_reason,
                   coalesce(c.valid_from, c.observed_at) AS valid_from,
                   c.valid_to AS valid_to,
                   c.observed_at AS observed_at,
                   coalesce(c.recorded_at, c.observed_at) AS recorded_at,
                   c.verified_at AS verified_at,
                   collect(DISTINCT e.source_id) AS evidence_sources
            ORDER BY c.id ASC
            """,
            {"workspace_id": self.workspace_id, "q": query, "env": environment},
        )

        items: list[RetrievedItem] = []

        for row in claims:
            cid = row["claim_id"]
            if historical_mode == HistoricalMode.APPLICABLE_AT:
                vf = normalize_utc(row["valid_from"] or row["observed_at"])
                vt = normalize_utc(row["valid_to"]) if row["valid_to"] else None
                if vf > as_of or (vt is not None and vt <= as_of):
                    continue
                trans = self.store.single(
                    """
                    MATCH (c:Claim {id: $cid})-[:HAS_TRANSITION]->(st:StateTransition)
                    WHERE st.effective_at <= $as_of
                    RETURN st.to_status AS to_status,
                           st.freshness_state AS freshness_state,
                           st.reason AS reason,
                           st.revision AS revision,
                           st.effective_at AS ts
                    ORDER BY st.effective_at DESC, coalesce(st.seq, 0) DESC
                    LIMIT 1
                    """,
                    {"cid": cid, "as_of": as_of},
                )
            else:
                rec = normalize_utc(row["recorded_at"] or row["observed_at"])
                if rec > as_of:
                    continue
                trans = self.store.single(
                    """
                    MATCH (c:Claim {id: $cid})-[:HAS_TRANSITION]->(st:StateTransition)
                    WHERE st.recorded_at <= $as_of
                    RETURN st.to_status AS to_status,
                           st.freshness_state AS freshness_state,
                           st.reason AS reason,
                           st.revision AS revision,
                           st.recorded_at AS ts
                    ORDER BY st.recorded_at DESC, coalesce(st.seq, 0) DESC
                    LIMIT 1
                    """,
                    {"cid": cid, "as_of": as_of},
                )

            if trans:
                hist_status = trans["to_status"]
                hist_freshness = trans["freshness_state"] or "unknown"
                hist_rev = int(trans["revision"] or row["revision"])
                hist_reason = trans["reason"]
            else:
                # Fallback for un-migrated read-only stores lacking StateTransition nodes
                hist_status = row["status"]
                hist_freshness = row["freshness_state"]
                hist_rev = int(row["revision"])
                hist_reason = row["stale_reason"]

            if (
                historical_mode == HistoricalMode.APPLICABLE_AT
                and hist_status in {ClaimStatus.SUPERSEDED.value, ClaimStatus.INVALID.value, ClaimStatus.ARCHIVED.value}
            ):
                continue

            rev_snap = self.store.single(
                """
                MATCH (c:Claim {id: $cid})-[:HAS_REVISION]->(cr:ContextRevision {revision: $rev})
                RETURN cr.statement AS statement,
                       cr.subject AS subject,
                       cr.predicate AS predicate,
                       cr.object_value AS object_value,
                       cr.environment AS environment,
                       cr.authority AS authority,
                       cr.confidence AS confidence
                """,
                {"cid": cid, "rev": hist_rev},
            )

            warning = hist_reason if hist_status != ClaimStatus.VERIFIED.value else None
            vt_visible = row["valid_to"] if row["valid_to"] and normalize_utc(row["valid_to"]) <= as_of else None

            items.append(
                RetrievedItem(
                    claim_id=cid,
                    statement=(rev_snap["statement"] if rev_snap else row["statement"]),
                    subject=(rev_snap["subject"] if rev_snap else row["subject"]),
                    predicate=(rev_snap["predicate"] if rev_snap else row["predicate"]),
                    object_value=(rev_snap["object_value"] if rev_snap else row["object_value"]),
                    environment=(rev_snap["environment"] if rev_snap else row["environment"]),
                    status=hist_status,
                    revision=hist_rev,
                    freshness_state=hist_freshness,
                    confidence=float(rev_snap["confidence"] if rev_snap else row["confidence"]),
                    authority=(rev_snap["authority"] if rev_snap else row["authority"]),
                    valid_from=row["valid_from"] or "",
                    valid_to=vt_visible,
                    observed_at=row["observed_at"] or "",
                    recorded_at=row["recorded_at"] or "",
                    verified_at=(
                        row["verified_at"]
                        if row["verified_at"] and normalize_utc(row["verified_at"]) <= as_of
                        else None
                    ),
                    warning=warning,
                    evidence_sources=[src for src in row["evidence_sources"] if src],
                )
            )

        return RetrievalResult(
            query=query,
            policy=RetrievalPolicy.HISTORICAL.value,
            items=items,
            blocked=[],
            as_of=as_of,
            historical_mode=historical_mode.value,
        )

    def inspect(self, target_id: str) -> dict[str, Any]:
        """Inspect a claim or decision with its provenance, dependencies, transitions, and repair tasks."""
        claim = self.store.single(
            """
            MATCH (c:Claim {id: $id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN c.id AS id, c.kind AS kind, c.subject AS subject, c.predicate AS predicate,
                   c.object_value AS object_value, c.statement AS statement,
                   c.environment AS environment, c.status AS status,
                   coalesce(c.freshness_state, 'unknown') AS freshness_state,
                   coalesce(c.confidence, 0.7) AS confidence,
                   coalesce(c.authority, 'secondary') AS authority,
                   c.revision AS revision,
                   c.stale_reason AS stale_reason, c.observed_at AS observed_at,
                   coalesce(c.recorded_at, c.observed_at) AS recorded_at,
                   c.valid_from AS valid_from, c.valid_to AS valid_to,
                   c.verified_at AS verified_at
            """,
            {"id": target_id, "workspace_id": self.workspace_id},
        )
        if claim:
            evidence = self.store.query(
                """
                MATCH (c:Claim {id: $id})-[:SUPPORTED_BY]->(e:Evidence)-[:DERIVED_FROM|VERIFIED_AGAINST]->(r:SourceRevision)
                MATCH (s:Source)-[:HAS_REVISION]->(r)
                WITH e, s, collect(DISTINCT r.id) AS rev_ids, max(r.revision_number) AS max_rev
                RETURN e.id AS evidence_id, s.id AS source_id,
                       CASE WHEN s.active_revision_id IN rev_ids THEN s.active_revision_id ELSE e.revision_id END AS revision_id,
                       max_rev AS revision_number,
                       e.section_hint AS section_hint,
                       (s.active_revision_id IN rev_ids) AS is_current_revision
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
            conflicts = self.store.query(
                """
                MATCH (c:Claim {id: $id})-[rel:CONTRADICTED_BY]->(other:Claim)
                RETURN other.id AS id, other.status AS status, other.statement AS statement,
                       coalesce(rel.resolved, false) AS resolved, rel.reason AS reason
                """,
                {"id": target_id},
            )
            transitions = self.store.query(
                """
                MATCH (c:Claim {id: $id})-[:HAS_TRANSITION]->(st:StateTransition)
                RETURN st.id AS id, st.from_status AS from_status, st.to_status AS to_status,
                       st.reason AS reason, st.actor AS actor, st.effective_at AS effective_at,
                       st.recorded_at AS recorded_at
                ORDER BY st.recorded_at ASC, coalesce(st.seq, 0) ASC
                """,
                {"id": target_id},
            )
            decisions = self.store.query(
                """
                MATCH (d:Decision)-[u:USED_CONTEXT]->(c:Claim {id: $id})
                RETURN d.id AS id, d.summary AS summary, d.execution_status AS execution_status,
                       d.integrity_status AS integrity_status, coalesce(u.historical, false) AS historical
                """,
                {"id": target_id},
            )
            tasks = self.store.query(
                """
                MATCH (t:RepairTask)-[:FOR_TARGET]->(c:Claim {id: $id})
                RETURN t.id AS id, t.status AS status, coalesce(t.task_kind, 'revalidation') AS task_kind,
                       t.reason AS reason, t.created_at AS created_at, t.resolved_at AS resolved_at
                """,
                {"id": target_id},
            )
            return {
                "kind": "claim",
                "record": claim,
                "evidence": evidence,
                "upstream_dependencies": upstream,
                "downstream_dependents": downstream,
                "conflicts": conflicts,
                "transitions": transitions,
                "used_by_decisions": decisions,
                "repair_tasks": tasks,
            }

        decision = self.store.single(
            """
            MATCH (d:Decision {id: $id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN d.id AS id, d.summary AS summary, d.execution_status AS execution_status,
                   d.integrity_status AS integrity_status, d.owner AS owner, d.created_at AS created_at,
                   d.remediated_at AS remediated_at, d.remediated_by AS remediated_by,
                   d.remediation_note AS remediation_note, d.action_taken AS action_taken
            """,
            {"id": target_id, "workspace_id": self.workspace_id},
        )
        if decision:
            inputs = self.store.query(
                """
                MATCH (d:Decision {id: $id})-[u:USED_CONTEXT]->(c:Claim)
                RETURN c.id AS claim_id, c.status AS status, c.statement AS statement,
                       coalesce(u.historical, false) AS historical,
                       u.recorded_status AS recorded_status,
                       u.recorded_revision AS recorded_revision
                """,
                {"id": target_id},
            )
            tasks = self.store.query(
                """
                MATCH (t:RepairTask)-[:FOR_TARGET]->(d:Decision {id: $id})
                RETURN t.id AS id, t.status AS status, coalesce(t.task_kind, 'remediation') AS task_kind,
                       t.reason AS reason, t.created_at AS created_at, t.resolved_at AS resolved_at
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
        actor: str = "operator",
        confidence: float | None = None,
        authority: AuthorityLevel | str | None = None,
        section_hint: str | None = None,
        timestamp: str | None = None,
    ) -> RepairResult:
        """Create a verified revision superseding an affected claim while preserving history."""
        now = normalize_utc(timestamp)
        old = self.store.single(
            """
            MATCH (c:Claim {id: $claim_id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN c.id AS id, c.kind AS kind, c.subject AS subject, c.predicate AS predicate,
                   c.environment AS environment, c.revision AS revision,
                   c.status AS status, c.verification_policy AS policy,
                   coalesce(c.confidence, 0.7) AS confidence,
                   coalesce(c.authority, 'secondary') AS authority,
                   coalesce(c.required_evidence, 1) AS required_evidence
            """,
            {"claim_id": claim_id, "workspace_id": self.workspace_id},
        )
        if not old:
            raise ValueError(f"Unknown claim '{claim_id}' in workspace '{self.workspace_id}'.")

        src = self.store.single(
            """
            MATCH (s:Source {id: $source_id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN s.active_revision_id AS active_rev_id, coalesce(s.status, 'available') AS status
            """,
            {"source_id": source_id, "workspace_id": self.workspace_id},
        )
        if not src or not src["active_rev_id"]:
            raise ValueError(f"Unknown source '{source_id}' in workspace '{self.workspace_id}'.")
        if src["status"] == "unavailable":
            raise ValueError(f"Cannot repair using unavailable source '{source_id}'.")

        next_rev = int(old["revision"]) + 1
        base_id = claim_id.split("_v", 1)[0]
        target_id = new_claim_id or f"{base_id}_v{next_rev}"
        rev_id = src["active_rev_id"]
        evidence_id = f"ev_{target_id}_{rev_id}"
        eff_conf = confidence if confidence is not None else min(max(float(old["confidence"]), 0.7), 0.95)
        eff_auth = AuthorityLevel(authority).value if authority is not None else old["authority"]
        note_text = resolution_note or f"Reconciled against {rev_id}"

        with self.store.transaction():
            cr_id = f"cr_{target_id}_r{next_rev}"
            self.store.execute(
                """
                MATCH (w:Workspace {id: $workspace_id})
                MATCH (old:Claim {id: $old_id})
                MATCH (r:SourceRevision {id: $rev_id})
                SET old.status = 'superseded',
                    old.freshness_state = 'expired',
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
                    freshness_state: 'fresh',
                    confidence: $confidence,
                    authority: $authority,
                    required_evidence: $required_evidence,
                    revision: $next_rev,
                    verification_policy: $policy,
                    observed_at: $now,
                    recorded_at: $now,
                    verified_at: $now,
                    valid_from: $now,
                    resolution_note: $note
                })
                CREATE (cr:ContextRevision {
                    id: $cr_id,
                    claim_id: $new_id,
                    revision: $next_rev,
                    subject: $subject,
                    predicate: $predicate,
                    object_value: $object_value,
                    statement: $statement,
                    environment: $environment,
                    authority: $authority,
                    confidence: $confidence,
                    valid_from: $now,
                    observed_at: $now,
                    recorded_at: $now
                })
                CREATE (ev:Evidence {
                    id: $evidence_id,
                    source_id: $source_id,
                    revision_id: $rev_id,
                    section_hint: $section_hint,
                    recorded_at: $now
                })
                CREATE (new_c)-[:BELONGS_TO]->(w)
                CREATE (new_c)-[:HAS_REVISION]->(cr)
                CREATE (new_c)-[:SUPERSEDES]->(old)
                CREATE (new_c)-[:SUPPORTED_BY]->(ev)
                CREATE (ev)-[:DERIVED_FROM]->(r)
                """,
                {
                    "workspace_id": self.workspace_id,
                    "old_id": claim_id,
                    "new_id": target_id,
                    "cr_id": cr_id,
                    "rev_id": rev_id,
                    "kind": old["kind"],
                    "subject": old["subject"],
                    "predicate": old["predicate"],
                    "object_value": new_object_value,
                    "statement": new_statement,
                    "environment": old["environment"],
                    "confidence": eff_conf,
                    "authority": eff_auth,
                    "required_evidence": int(old["required_evidence"]),
                    "next_rev": next_rev,
                    "policy": old["policy"],
                    "now": now,
                    "note": note_text,
                    "evidence_id": evidence_id,
                    "source_id": source_id,
                    "section_hint": section_hint,
                },
            )

            self._append_transition(
                claim_id,
                from_status=old["status"],
                to_status=ClaimStatus.SUPERSEDED.value,
                freshness_state=FreshnessState.EXPIRED.value,
                reason=f"Superseded by {target_id}: {note_text}",
                actor=actor,
                revision=int(old["revision"]),
                effective_at=now,
                recorded_at=now,
            )
            self._append_transition(
                target_id,
                from_status=None,
                to_status=ClaimStatus.VERIFIED.value,
                freshness_state=FreshnessState.FRESH.value,
                reason=note_text,
                actor=actor,
                revision=next_rev,
                effective_at=now,
                recorded_at=now,
            )

            task_res = self.store.single(
                """
                MATCH (t:RepairTask)-[:FOR_TARGET]->(old:Claim {id: $old_id})
                WHERE t.status = 'open'
                SET t.status = 'resolved',
                    t.resolved_at = $now,
                    t.resolution_note = $note
                RETURN count(t) AS resolved_count
                """,
                {"old_id": claim_id, "now": now, "note": note_text},
            )
            resolved_count = int(task_res["resolved_count"]) if task_res else 0

            self.store.execute(
                """
                MATCH (down:Claim)-[r:DEPENDS_ON]->(old:Claim {id: $old_id})
                MATCH (new_c:Claim {id: $new_id})
                WHERE NOT down.status IN ['superseded', 'archived']
                CREATE (down)-[:DEPENDS_ON {semantics: r.semantics}]->(new_c)
                """,
                {"old_id": claim_id, "new_id": target_id},
            )
            # Keep original USED_CONTEXT edges marked historical; attach active non-executed decisions to new revision,
            # while executed decisions preserve their historical basis and stay remediation_required.
            self.store.execute(
                """
                MATCH (d:Decision)-[u:USED_CONTEXT]->(old:Claim {id: $old_id})
                MATCH (new_c:Claim {id: $new_id})
                WHERE coalesce(u.historical, false) = false
                  AND coalesce(d.execution_status, 'proposed') <> 'executed'
                SET u.historical = true
                CREATE (d)-[:USED_CONTEXT {historical: false, recorded_status: 'verified', recorded_revision: $next_rev}]->(new_c)
                """,
                {"old_id": claim_id, "new_id": target_id, "next_rev": next_rev},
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

            restored_decisions, remediation_required = self._reconcile_decisions(now=now)

        return RepairResult(
            old_claim_id=claim_id,
            new_claim_id=target_id,
            new_revision=next_rev,
            resolved_tasks=resolved_count,
            downstream_pending_claims=sorted(downstream_pending),
            restored_decisions=sorted(restored_decisions),
            remediation_required_decisions=sorted(remediation_required),
        )

    def resolve_dispute(
        self,
        *,
        winning_claim_id: str,
        resolution_note: str,
        actor: str,
        evidence_source_id: str | None = None,
        target_conflict_ids: list[str] | None = None,
        timestamp: str | None = None,
    ) -> DisputeResolutionResult:
        """Resolve specific contradictions with evidence, actor attribution, and policy checks."""
        if not resolution_note or not resolution_note.strip():
            raise ValueError("A non-empty resolution_note is required to resolve a dispute.")
        if not actor or not actor.strip():
            raise ValueError("A non-empty actor identifier is required to resolve a dispute.")

        now = normalize_utc(timestamp)
        winner = self.store.single(
            """
            MATCH (c:Claim {id: $id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN c.id AS id, c.status AS status, c.subject AS subject, c.predicate AS predicate,
                   c.environment AS environment, c.revision AS revision,
                   coalesce(c.required_evidence, 1) AS required_evidence
            """,
            {"id": winning_claim_id, "workspace_id": self.workspace_id},
        )
        if not winner:
            raise ValueError(f"Unknown claim '{winning_claim_id}' in workspace '{self.workspace_id}'.")

        active_conflicts = self.store.query(
            """
            MATCH (c:Claim {id: $id})-[rel:CONTRADICTED_BY]->(other:Claim)
            WHERE coalesce(rel.resolved, false) = false
              AND NOT other.status IN ['invalid', 'superseded', 'archived']
            RETURN DISTINCT other.id AS id, other.status AS status, other.revision AS revision,
                            other.subject AS subject, other.predicate AS predicate,
                            other.environment AS environment
            """,
            {"id": winning_claim_id},
        )
        if not active_conflicts:
            raise ValueError(f"Claim '{winning_claim_id}' has no unresolved contradictions.")

        conflict_map = {r["id"]: r for r in active_conflicts}
        if target_conflict_ids is not None:
            unknown = [cid for cid in target_conflict_ids if cid not in conflict_map]
            if unknown:
                raise ValueError(
                    f"Target conflicts {unknown} are not active contradictions of '{winning_claim_id}'."
                )
            covered_ids = list(dict.fromkeys(target_conflict_ids))
        else:
            covered_ids = list(conflict_map.keys())

        if not covered_ids:
            raise ValueError("At least one target conflict must be specified.")

        for cid in covered_ids:
            other = conflict_map[cid]
            if (
                other["subject"] != winner["subject"]
                or other["predicate"] != winner["predicate"]
                or other["environment"] != winner["environment"]
            ):
                raise ValueError(
                    f"Scope/subject mismatch between '{winning_claim_id}' and '{cid}'; cannot resolve across scopes."
                )

        with self.store.transaction():
            ev_id_used: str | None = None
            if evidence_source_id:
                src = self.store.single(
                    """
                    MATCH (s:Source {id: $source_id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
                    RETURN s.active_revision_id AS active_rev_id, coalesce(s.status, 'available') AS status
                    """,
                    {"source_id": evidence_source_id, "workspace_id": self.workspace_id},
                )
                if not src or not src["active_rev_id"]:
                    raise ValueError(f"Unknown supporting source '{evidence_source_id}'.")
                if src["status"] == "unavailable":
                    raise ValueError(f"Supporting source '{evidence_source_id}' is currently unavailable.")
                rev_id = src["active_rev_id"]
                ev_id_used = f"ev_{winning_claim_id}_{rev_id}_{uuid4().hex[:6]}"
                self.store.execute(
                    """
                    MATCH (c:Claim {id: $cid})
                    MATCH (r:SourceRevision {id: $rev_id})
                    CREATE (ev:Evidence {
                        id: $ev_id,
                        source_id: $source_id,
                        revision_id: $rev_id,
                        recorded_at: $now,
                        resolution_actor: $actor
                    })
                    CREATE (c)-[:SUPPORTED_BY]->(ev)
                    CREATE (ev)-[:DERIVED_FROM]->(r)
                    """,
                    {
                        "cid": winning_claim_id,
                        "rev_id": rev_id,
                        "ev_id": ev_id_used,
                        "source_id": evidence_source_id,
                        "now": now,
                        "actor": actor,
                    },
                )

            # Policy check: winning claim must have enough active current evidence sources
            cur_ev = self.store.single(
                """
                MATCH (c:Claim {id: $cid})-[:SUPPORTED_BY]->(ev:Evidence)-[:DERIVED_FROM|VERIFIED_AGAINST]->(r:SourceRevision)
                MATCH (s:Source)-[:HAS_REVISION]->(r)
                WHERE coalesce(s.status, 'available') = 'available' AND s.active_revision_id = r.id
                RETURN count(DISTINCT s.id) AS active_sources
                """,
                {"cid": winning_claim_id},
            )
            active_sources = int(cur_ev["active_sources"]) if cur_ev else 0
            req_ev = int(winner["required_evidence"] or 1)
            if active_sources < req_ev:
                raise ValueError(
                    f"Cannot verify '{winning_claim_id}': requires {req_ev} active evidence source(s), found {active_sources}."
                )

            res_event_id = _new_id("res")
            self.store.execute(
                """
                MATCH (w:Workspace {id: $workspace_id})
                MATCH (win:Claim {id: $win_id})
                CREATE (re:ResolutionEvent {
                    id: $res_id,
                    winning_claim_id: $win_id,
                    actor: $actor,
                    resolution_note: $note,
                    evidence_id: $ev_id,
                    recorded_at: $now
                })
                CREATE (re)-[:BELONGS_TO]->(w)
                CREATE (re)-[:RESOLVED_CLAIM]->(win)
                """,
                {
                    "workspace_id": self.workspace_id,
                    "win_id": winning_claim_id,
                    "res_id": res_event_id,
                    "actor": actor,
                    "note": resolution_note,
                    "ev_id": ev_id_used,
                    "now": now,
                },
            )

            resolved_tasks = 0
            cascaded_stale: list[str] = []
            for loser_id in covered_ids:
                loser = conflict_map[loser_id]
                self.store.execute(
                    """
                    MATCH (win:Claim {id: $win_id})
                    MATCH (lose:Claim {id: $lose_id})
                    MATCH (re:ResolutionEvent {id: $res_id})
                    SET lose.status = 'invalid',
                        lose.freshness_state = 'expired',
                        lose.valid_to = $now,
                        lose.stale_reason = $reason,
                        lose.updated_at = $now
                    CREATE (re)-[:INVALIDATED_CLAIM]->(lose)
                    WITH win, lose
                    MATCH (win)-[r1:CONTRADICTED_BY]->(lose)
                    SET r1.resolved = true, r1.resolved_at = $now, r1.resolved_by = $actor
                    WITH win, lose
                    MATCH (lose)-[r2:CONTRADICTED_BY]->(win)
                    SET r2.resolved = true, r2.resolved_at = $now, r2.resolved_by = $actor
                    """,
                    {
                        "win_id": winning_claim_id,
                        "lose_id": loser_id,
                        "res_id": res_event_id,
                        "now": now,
                        "actor": actor,
                        "reason": f"Invalidated by resolution {res_event_id} ({actor}): {resolution_note}",
                    },
                )
                self._append_transition(
                    loser_id,
                    from_status=loser["status"],
                    to_status=ClaimStatus.INVALID.value,
                    freshness_state=FreshnessState.EXPIRED.value,
                    reason=f"Invalidated in favor of {winning_claim_id}: {resolution_note}",
                    actor=actor,
                    revision=int(loser["revision"] or 1),
                    effective_at=now,
                    recorded_at=now,
                )
                t_res = self.store.single(
                    """
                    MATCH (t:RepairTask)-[:FOR_TARGET]->(lose:Claim {id: $lose_id})
                    WHERE t.status = 'open'
                    SET t.status = 'resolved', t.resolved_at = $now, t.resolution_note = $note
                    RETURN count(t) AS n
                    """,
                    {"lose_id": loser_id, "now": now, "note": resolution_note},
                )
                resolved_tasks += int(t_res["n"]) if t_res else 0

            cascaded_stale, _ = self._cascade_from_roots(
                initial_roots=covered_ids,
                invalidated_set=set(covered_ids),
                event_id=res_event_id,
                now=now,
            )
            self._flag_affected_decisions(
                affected_claim_ids=list(set(covered_ids) | set(cascaded_stale)),
                event_id=res_event_id,
                now=now,
            )

            remaining_rows = self.store.query(
                """
                MATCH (win:Claim {id: $win_id})-[rel:CONTRADICTED_BY]->(other:Claim)
                WHERE coalesce(rel.resolved, false) = false
                  AND NOT other.status IN ['invalid', 'superseded', 'archived']
                RETURN DISTINCT other.id AS id
                """,
                {"win_id": winning_claim_id},
            )
            remaining_conflicts = sorted(r["id"] for r in remaining_rows)

            if remaining_conflicts:
                winning_status = ClaimStatus.DISPUTED.value
            else:
                # Check if any propagating upstream claim of the winner is non-verified
                bad_up = self.store.single(
                    """
                    MATCH (win:Claim {id: $win_id})-[r:DEPENDS_ON]->(up:Claim)
                    WHERE coalesce(r.semantics, 'requires') IN ['requires', 'derived_from', 'constrained_by']
                      AND up.status <> 'verified'
                    RETURN count(up) AS bad_count
                    """,
                    {"win_id": winning_claim_id},
                )
                if bad_up and int(bad_up["bad_count"]) > 0:
                    winning_status = ClaimStatus.STALE.value
                    winning_freshness = FreshnessState.STALE.value
                else:
                    winning_status = ClaimStatus.VERIFIED.value
                    winning_freshness = FreshnessState.FRESH.value

                self.store.execute(
                    """
                    MATCH (win:Claim {id: $win_id})
                    SET win.status = $status,
                        win.freshness_state = $freshness,
                        win.stale_reason = null,
                        win.verified_at = CASE WHEN $status = 'verified' THEN $now ELSE win.verified_at END,
                        win.updated_at = $now
                    """,
                    {
                        "win_id": winning_claim_id,
                        "status": winning_status,
                        "freshness": winning_freshness,
                        "now": now,
                    },
                )
                self._append_transition(
                    winning_claim_id,
                    from_status=winner["status"],
                    to_status=winning_status,
                    freshness_state=winning_freshness,
                    reason=f"Resolved dispute ({res_event_id}): {resolution_note}",
                    actor=actor,
                    revision=int(winner["revision"] or 1),
                    effective_at=now,
                    recorded_at=now,
                )
                win_task = self.store.single(
                    """
                    MATCH (t:RepairTask)-[:FOR_TARGET]->(win:Claim {id: $win_id})
                    WHERE t.status = 'open' AND coalesce(t.task_kind, 'dispute') = 'dispute'
                    SET t.status = 'resolved', t.resolved_at = $now, t.resolution_note = $note
                    RETURN count(t) AS n
                    """,
                    {"win_id": winning_claim_id, "now": now, "note": resolution_note},
                )
                resolved_tasks += int(win_task["n"]) if win_task else 0

            restored_decisions, remediation_decisions = self._reconcile_decisions(now=now)

        return DisputeResolutionResult(
            winning_claim_id=winning_claim_id,
            winning_status=winning_status,
            invalidated_claim_ids=sorted(covered_ids),
            remaining_conflicts=remaining_conflicts,
            resolution_event_id=res_event_id,
            resolved_tasks=resolved_tasks,
            cascaded_stale_claims=sorted(set(cascaded_stale)),
            restored_decisions=sorted(restored_decisions),
            remediation_required_decisions=sorted(remediation_decisions),
        )

    def request_revalidation(
        self,
        claim_id: str,
        *,
        reason: str = "Manual revalidation requested",
        actor: str = "operator",
        timestamp: str | None = None,
    ) -> dict[str, Any]:
        """Flag an existing claim as revalidating and ensure an open RepairTask exists."""
        now = normalize_utc(timestamp)
        existing = self.store.single(
            """
            MATCH (c:Claim {id: $id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN c.id AS id, c.status AS status, c.revision AS revision
            """,
            {"id": claim_id, "workspace_id": self.workspace_id},
        )
        if not existing:
            raise ValueError(f"Unknown claim '{claim_id}' in workspace '{self.workspace_id}'.")
        if existing["status"] in {ClaimStatus.SUPERSEDED.value, ClaimStatus.INVALID.value, ClaimStatus.ARCHIVED.value}:
            raise ValueError(f"Cannot request revalidation for terminal claim state '{existing['status']}'.")

        with self.store.transaction():
            self.store.execute(
                """
                MATCH (c:Claim {id: $id})
                SET c.status = 'revalidating',
                    c.freshness_state = 'stale',
                    c.stale_reason = $reason,
                    c.updated_at = $now
                """,
                {"id": claim_id, "reason": reason, "now": now},
            )
            self._append_transition(
                claim_id,
                from_status=existing["status"],
                to_status=ClaimStatus.REVALIDATING.value,
                freshness_state=FreshnessState.STALE.value,
                reason=reason,
                actor=actor,
                revision=int(existing["revision"] or 1),
                effective_at=now,
                recorded_at=now,
            )
            self._ensure_open_repair_task(
                target_label="Claim",
                target_id=claim_id,
                reason=reason,
                now=now,
                task_id=_new_id("task"),
                task_kind="revalidation",
            )
        return {"claim_id": claim_id, "status": ClaimStatus.REVALIDATING.value, "reason": reason}

    def check_context(self, target_id: str) -> dict[str, Any]:
        """Assess integrity readiness of a claim or decision without mutating state."""
        inspected = self.inspect(target_id)
        rec = inspected["record"]
        if inspected["kind"] == "claim":
            status = rec["status"]
            evidence = inspected.get("evidence", [])
            has_current_ev = any(bool(ev.get("is_current_revision")) for ev in evidence)
            unresolved_conflicts = [c for c in inspected.get("conflicts", []) if not c.get("resolved")]
            open_tasks = [t for t in inspected.get("repair_tasks", []) if t.get("status") == "open"]
            ready = status == ClaimStatus.VERIFIED.value and has_current_ev and not unresolved_conflicts
            return {
                "target_id": target_id,
                "kind": "claim",
                "status": status,
                "freshness_state": rec["freshness_state"],
                "confidence": rec["confidence"],
                "authority": rec["authority"],
                "strict_eligible": ready,
                "has_current_evidence": has_current_ev,
                "unresolved_conflicts": len(unresolved_conflicts),
                "open_repair_tasks": len(open_tasks),
                "reason": rec.get("stale_reason"),
            }

        status = rec["integrity_status"]
        open_tasks = [t for t in inspected.get("repair_tasks", []) if t.get("status") == "open"]
        return {
            "target_id": target_id,
            "kind": "decision",
            "execution_status": rec["execution_status"],
            "integrity_status": status,
            "strict_eligible": status in {DecisionIntegrityStatus.VERIFIED.value, DecisionIntegrityStatus.REMEDIATED.value},
            "open_repair_tasks": len(open_tasks),
        }

    def archive_claim(
        self,
        claim_id: str,
        *,
        actor: str = "operator",
        reason: str = "Archived out of active retrieval",
        timestamp: str | None = None,
    ) -> dict[str, Any]:
        """Archive a claim while preserving full historical transitions."""
        now = normalize_utc(timestamp)
        existing = self.store.single(
            """
            MATCH (c:Claim {id: $id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN c.id AS id, c.status AS status, c.revision AS revision
            """,
            {"id": claim_id, "workspace_id": self.workspace_id},
        )
        if not existing:
            raise ValueError(f"Unknown claim '{claim_id}' in workspace '{self.workspace_id}'.")

        with self.store.transaction():
            self.store.execute(
                """
                MATCH (c:Claim {id: $id})
                SET c.status = 'archived',
                    c.freshness_state = 'expired',
                    c.valid_to = coalesce(c.valid_to, $now),
                    c.stale_reason = $reason,
                    c.updated_at = $now
                """,
                {"id": claim_id, "now": now, "reason": reason},
            )
            self._append_transition(
                claim_id,
                from_status=existing["status"],
                to_status=ClaimStatus.ARCHIVED.value,
                freshness_state=FreshnessState.EXPIRED.value,
                reason=reason,
                actor=actor,
                revision=int(existing["revision"] or 1),
                effective_at=now,
                recorded_at=now,
            )
        return {"claim_id": claim_id, "status": ClaimStatus.ARCHIVED.value, "archived_at": now}

    def remediate_decision(
        self,
        *,
        decision_id: str,
        actor: str,
        remediation_note: str,
        action_taken: str,
        timestamp: str | None = None,
    ) -> DecisionRemediationResult:
        """Explicitly record remediation for an executed or flagged decision."""
        if not actor or not actor.strip():
            raise ValueError("A non-empty actor is required to remediate a decision.")
        if not remediation_note or not remediation_note.strip():
            raise ValueError("A non-empty remediation_note is required.")
        if not action_taken or not action_taken.strip():
            raise ValueError("A non-empty action_taken description is required.")

        now = normalize_utc(timestamp)
        existing = self.store.single(
            """
            MATCH (d:Decision {id: $id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN d.id AS id, d.execution_status AS execution_status, d.integrity_status AS integrity_status
            """,
            {"id": decision_id, "workspace_id": self.workspace_id},
        )
        if not existing:
            raise ValueError(f"Unknown decision '{decision_id}' in workspace '{self.workspace_id}'.")

        new_integrity = (
            DecisionIntegrityStatus.REMEDIATED.value
            if existing["execution_status"] == DecisionStatus.EXECUTED.value
            else DecisionIntegrityStatus.VERIFIED.value
        )
        with self.store.transaction():
            self.store.execute(
                """
                MATCH (d:Decision {id: $id})
                SET d.integrity_status = $status,
                    d.remediated_at = $now,
                    d.remediated_by = $actor,
                    d.remediation_note = $note,
                    d.action_taken = $action,
                    d.updated_at = $now
                """,
                {
                    "id": decision_id,
                    "status": new_integrity,
                    "now": now,
                    "actor": actor,
                    "note": remediation_note,
                    "action": action_taken,
                },
            )
            t_res = self.store.single(
                """
                MATCH (t:RepairTask)-[:FOR_TARGET]->(d:Decision {id: $id})
                WHERE t.status = 'open'
                SET t.status = 'resolved', t.resolved_at = $now, t.resolution_note = $note
                RETURN count(t) AS n
                """,
                {"id": decision_id, "now": now, "note": remediation_note},
            )
            resolved_count = int(t_res["n"]) if t_res else 0

        return DecisionRemediationResult(
            decision_id=decision_id,
            integrity_status=new_integrity,
            actor=actor,
            remediation_note=remediation_note,
            action_taken=action_taken,
            resolved_tasks=resolved_count,
            remediated_at=now,
        )

    def _reconcile_decisions(self, *, now: str) -> tuple[list[str], list[str]]:
        """Auto-restore proposed/pending decisions; keep executed decisions flagged for remediation."""
        rows = self.store.query(
            """
            MATCH (d:Decision)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            WHERE d.integrity_status IN ['needs_review', 'remediation_required']
            OPTIONAL MATCH (d)-[u:USED_CONTEXT]->(bad:Claim)
            WHERE coalesce(u.historical, false) = false AND bad.status <> 'verified'
            WITH d, count(bad) AS non_verified_count
            WHERE non_verified_count = 0 OR coalesce(d.execution_status, 'proposed') = 'executed'
            RETURN d.id AS id, coalesce(d.execution_status, 'proposed') AS execution_status
            """,
            {"workspace_id": self.workspace_id},
        )
        restored: list[str] = []
        still_remediation: list[str] = []
        for row in rows:
            did = row["id"]
            if row["execution_status"] == DecisionStatus.EXECUTED.value:
                # Executed decisions NEVER auto-clear simply because knowledge claims were repaired.
                still_remediation.append(did)
                continue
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
        return restored, still_remediation

    def list_sources(self) -> list[dict[str, Any]]:
        """List all registered sources and their active revisions."""
        sources = self.store.query(
            """
            MATCH (s:Source)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            OPTIONAL MATCH (s)-[:HAS_REVISION]->(r:SourceRevision {id: s.active_revision_id})
            RETURN s.id AS id,
                   s.uri AS uri,
                   s.title AS title,
                   coalesce(s.status, 'available') AS status,
                   s.latest_revision AS latest_revision,
                   s.active_revision_id AS active_revision_id,
                   r.content_hash AS content_hash,
                   r.observed_at AS observed_at
            ORDER BY s.id ASC
            """,
            {"workspace_id": self.workspace_id},
        )
        link_rows = self.store.query(
            """
            MATCH (s:Source)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            MATCH (c:Claim)-[:SUPPORTED_BY]->(:Evidence)-[:DERIVED_FROM|VERIFIED_AGAINST]->(:SourceRevision)<-[:HAS_REVISION]-(s)
            WHERE NOT c.status IN ['superseded', 'archived']
            RETURN s.id AS source_id, count(DISTINCT c) AS linked_claims
            """,
            {"workspace_id": self.workspace_id},
        )
        counts = {row["source_id"]: int(row["linked_claims"]) for row in link_rows}
        for src in sources:
            src["linked_claims"] = counts.get(src["id"], 0)
        return sources

    def list_source_revisions(self, source_id: str) -> dict[str, Any]:
        """Return ordered revision history and SUPERSEDES lineage for a source."""
        source = self.store.single(
            """
            MATCH (s:Source {id: $source_id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN s.id AS id,
                   s.uri AS uri,
                   s.title AS title,
                   coalesce(s.status, 'available') AS status,
                   s.unavailable_reason AS unavailable_reason,
                   s.latest_revision AS latest_revision,
                   s.active_revision_id AS active_revision_id
            """,
            {"source_id": source_id, "workspace_id": self.workspace_id},
        )
        if not source:
            raise ValueError(f"Unknown source '{source_id}' in workspace '{self.workspace_id}'.")

        revisions = self.store.query(
            """
            MATCH (s:Source {id: $source_id})-[:HAS_REVISION]->(r:SourceRevision)
            OPTIONAL MATCH (r)-[:SUPERSEDES]->(prev:SourceRevision)
            RETURN r.id AS revision_id,
                   r.revision_number AS revision_number,
                   r.content_hash AS content_hash,
                   r.observed_at AS observed_at,
                   r.content AS content,
                   prev.id AS supersedes_revision_id
            ORDER BY r.revision_number DESC
            """,
            {"source_id": source_id},
        )
        for rev in revisions:
            rev["is_active"] = rev["revision_id"] == source["active_revision_id"]
        return {"source": source, "revisions": revisions}

    def list_claims(
        self,
        *,
        status: str | None = None,
        environment: str | None = None,
        include_historical: bool = False,
    ) -> list[dict[str, Any]]:
        """List claims in the workspace with integrity dimensions."""
        return self.store.query(
            """
            MATCH (c:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            WHERE ($include_hist OR NOT c.status IN ['superseded', 'archived'])
              AND ($status IS NULL OR c.status = $status)
              AND ($env IS NULL OR c.environment = $env)
            OPTIONAL MATCH (c)-[:SUPPORTED_BY]->(e:Evidence)
            RETURN c.id AS id,
                   c.kind AS kind,
                   c.subject AS subject,
                   c.predicate AS predicate,
                   c.object_value AS object_value,
                   c.statement AS statement,
                   c.environment AS environment,
                   c.status AS status,
                   coalesce(c.freshness_state, 'unknown') AS freshness_state,
                   coalesce(c.confidence, 0.7) AS confidence,
                   coalesce(c.authority, 'secondary') AS authority,
                   c.revision AS revision,
                   c.stale_reason AS stale_reason,
                   c.valid_from AS valid_from,
                   c.valid_to AS valid_to,
                   c.observed_at AS observed_at,
                   c.verified_at AS verified_at,
                   collect(DISTINCT e.source_id) AS evidence_sources
            ORDER BY c.id ASC
            """,
            {
                "workspace_id": self.workspace_id,
                "include_hist": include_historical,
                "status": status,
                "env": environment,
            },
        )

    def list_decisions(self) -> list[dict[str, Any]]:
        """List recorded agent decisions and their integrity statuses."""
        return self.store.query(
            """
            MATCH (d:Decision)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            OPTIONAL MATCH (d)-[u:USED_CONTEXT]->(c:Claim)
            RETURN d.id AS id,
                   d.summary AS summary,
                   d.execution_status AS execution_status,
                   d.integrity_status AS integrity_status,
                   d.owner AS owner,
                   d.created_at AS created_at,
                   d.remediated_at AS remediated_at,
                   d.remediated_by AS remediated_by,
                   d.remediation_note AS remediation_note,
                   collect(DISTINCT {claim_id: c.id, status: c.status, historical: coalesce(u.historical, false)}) AS claims
            ORDER BY d.id ASC
            """,
            {"workspace_id": self.workspace_id},
        )

    def list_repairs(self, *, status: str | None = "open") -> list[dict[str, Any]]:
        """List repair and remediation tasks in the workspace."""
        return self.store.query(
            """
            MATCH (t:RepairTask)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            WHERE ($status IS NULL OR t.status = $status)
            RETURN t.id AS id,
                   t.target_id AS target_id,
                   t.target_kind AS target_kind,
                   coalesce(t.task_kind, 'revalidation') AS task_kind,
                   t.status AS status,
                   t.reason AS reason,
                   t.created_at AS created_at,
                   t.resolved_at AS resolved_at,
                   t.resolution_note AS resolution_note
            ORDER BY t.created_at DESC, t.id ASC
            """,
            {"workspace_id": self.workspace_id, "status": status},
        )

    def list_events(self, *, limit: int = 50) -> list[dict[str, Any]]:
        """List invalidation, resolution, and state-transition events in reverse chronological order."""
        inv = self.store.query(
            """
            MATCH (e:InvalidationEvent)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN e.id AS id,
                   coalesce(e.kind, 'invalidation') AS event_type,
                   e.source_id AS actor_or_source,
                   coalesce(e.reason, 'Source revision ' + coalesce(e.new_revision_id, '')) AS summary,
                   e.created_at AS timestamp
            """,
            {"workspace_id": self.workspace_id},
        )
        res = self.store.query(
            """
            MATCH (re:ResolutionEvent)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN re.id AS id,
                   'dispute_resolution' AS event_type,
                   re.actor AS actor_or_source,
                   'Resolved ' + re.winning_claim_id + ': ' + re.resolution_note AS summary,
                   re.recorded_at AS timestamp
            """,
            {"workspace_id": self.workspace_id},
        )
        trans = self.store.query(
            """
            MATCH (c:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            MATCH (c)-[:HAS_TRANSITION]->(st:StateTransition)
            RETURN st.id AS id,
                   'state_transition' AS event_type,
                   st.actor AS actor_or_source,
                   c.id + ' -> ' + st.to_status + ' (' + st.reason + ')' AS summary,
                   st.recorded_at AS timestamp
            """,
            {"workspace_id": self.workspace_id},
        )
        combined = inv + res + trans
        combined.sort(key=lambda item: item.get("timestamp") or "", reverse=True)
        return combined[:limit]

    def export_graph(self) -> GraphSnapshot:
        """Export all workspace nodes and edges for visualization and audit."""
        sources = [
            {
                "id": s["id"],
                "kind": "source",
                "label": s["id"],
                "status": s["status"],
                "metadata": s,
            }
            for s in self.list_sources()
        ]
        claims = [
            {
                "id": c["id"],
                "kind": "claim",
                "label": c["id"],
                "status": c["status"],
                "metadata": c,
            }
            for c in self.list_claims(include_historical=True)
        ]
        decisions = [
            {
                "id": d["id"],
                "kind": "decision",
                "label": d["id"],
                "status": d["integrity_status"],
                "metadata": d,
            }
            for d in self.list_decisions()
        ]
        nodes = sources + claims + decisions

        edges: list[dict[str, Any]] = []
        src_claim_edges = self.store.query(
            """
            MATCH (s:Source)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            MATCH (s)-[:HAS_REVISION]->(r:SourceRevision)<-[:DERIVED_FROM|VERIFIED_AGAINST]-(:Evidence)<-[:SUPPORTED_BY]-(c:Claim)
            WITH s, c, collect(DISTINCT r.id) AS rev_ids, max(r.id) AS fallback_rev_id
            RETURN s.id AS source, c.id AS target,
                   CASE WHEN s.active_revision_id IN rev_ids THEN s.active_revision_id ELSE fallback_rev_id END AS revision_id,
                   (s.active_revision_id IN rev_ids) AS current
            """,
            {"workspace_id": self.workspace_id},
        )
        for row in src_claim_edges:
            edges.append(
                {
                    "id": f"e_src_{row['source']}_{row['target']}_{row['revision_id']}",
                    "source": row["source"],
                    "target": row["target"],
                    "type": "SUPPORTED_BY",
                    "semantics": "supports_revision" if row["current"] else "superseded_revision",
                }
            )

        dep_edges = self.store.query(
            """
            MATCH (c:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            MATCH (c)-[r:DEPENDS_ON]->(up:Claim)
            RETURN c.id AS source, up.id AS target, coalesce(r.semantics, 'requires') AS semantics
            """,
            {"workspace_id": self.workspace_id},
        )
        for row in dep_edges:
            edges.append(
                {
                    "id": f"e_dep_{row['source']}_{row['target']}_{row['semantics']}",
                    "source": row["source"],
                    "target": row["target"],
                    "type": "DEPENDS_ON",
                    "semantics": row["semantics"],
                }
            )

        sup_edges = self.store.query(
            """
            MATCH (n:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            MATCH (n)-[:SUPERSEDES]->(o:Claim)
            RETURN n.id AS source, o.id AS target
            """,
            {"workspace_id": self.workspace_id},
        )
        for row in sup_edges:
            edges.append(
                {
                    "id": f"e_sup_{row['source']}_{row['target']}",
                    "source": row["source"],
                    "target": row["target"],
                    "type": "SUPERSEDES",
                    "semantics": "supersedes",
                }
            )

        con_edges = self.store.query(
            """
            MATCH (a:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            MATCH (a)-[r:CONTRADICTED_BY]->(b:Claim)
            WHERE a.id < b.id
            RETURN a.id AS source, b.id AS target, coalesce(r.resolved, false) AS resolved
            """,
            {"workspace_id": self.workspace_id},
        )
        for row in con_edges:
            edges.append(
                {
                    "id": f"e_con_{row['source']}_{row['target']}",
                    "source": row["source"],
                    "target": row["target"],
                    "type": "CONTRADICTED_BY",
                    "semantics": "resolved" if row["resolved"] else "contradicts",
                }
            )

        dec_edges = self.store.query(
            """
            MATCH (d:Decision)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            MATCH (d)-[u:USED_CONTEXT]->(c:Claim)
            RETURN d.id AS source, c.id AS target, coalesce(u.historical, false) AS historical
            """,
            {"workspace_id": self.workspace_id},
        )
        for row in dec_edges:
            edges.append(
                {
                    "id": f"e_dec_{row['source']}_{row['target']}_{row['historical']}",
                    "source": row["source"],
                    "target": row["target"],
                    "type": "USED_CONTEXT",
                    "semantics": "historical" if row["historical"] else "used_context",
                }
            )

        return GraphSnapshot(
            workspace_id=self.workspace_id,
            nodes=nodes,
            edges=edges,
            summary=self.health().to_dict(),
        )

    def health(self) -> WorkspaceHealth:
        """Return workspace integrity summary counts across sources, claims, and decisions."""
        ws_row = self.store.single(
            """
            MATCH (w:Workspace {id: $workspace_id})
            RETURN coalesce(w.schema_version, 1) AS schema_version
            """,
            {"workspace_id": self.workspace_id},
        )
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
            if row["status"]
            in {
                DecisionIntegrityStatus.NEEDS_REVIEW.value,
                DecisionIntegrityStatus.REMEDIATION_REQUIRED.value,
            }
        )
        remediation_required = sum(
            int(row["n"])
            for row in dec_rows
            if row["status"] == DecisionIntegrityStatus.REMEDIATION_REQUIRED.value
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
            remediation_required_decisions=remediation_required,
            schema_version=int(ws_row["schema_version"]) if ws_row else 1,
        )

    def discover(
        self,
        paths: list[str | Path] | None = None,
        *,
        workspace_root: str | Path = ".",
        preview: bool = True,
        from_sources: bool = False,
        extractor: ContextExtractor | None = None,
    ) -> DiscoveryReport:
        """Acquire structured context candidates deterministically (or via optional extractor)."""
        if not preview and self.store.read_only:
            raise PermissionError("Cannot persist discovered candidates in read-only mode; use preview=True.")

        root = Path(workspace_root).resolve()
        existing_claims = [c["id"] for c in self.list_claims(include_historical=False)]
        stored_meta_rows = self.store.query(
            """
            MATCH (cc:ContextCandidate)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN cc.id AS id, cc.status AS status, cc.content_hash AS content_hash,
                   cc.accepted_claim_id AS accepted_claim_id,
                   cc.proposed_dependencies_json AS deps_json,
                   cc.statement AS statement, cc.object_value AS object_value,
                   cc.section_hint AS section_hint
            """,
            {"workspace_id": self.workspace_id},
        )
        stored_by_id = {r["id"]: r for r in stored_meta_rows}

        discovered: list[DiscoveredCandidate] = []
        errors: list[str] = []
        sources_scanned = 0
        skipped = 0

        if from_sources:
            src_rows = self.store.query(
                """
                MATCH (s:Source)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
                MATCH (s)-[:HAS_REVISION]->(r:SourceRevision {id: s.active_revision_id})
                WHERE coalesce(s.status, 'available') = 'available'
                RETURN s.id AS source_id, s.uri AS uri, r.id AS revision_id,
                       r.content_hash AS content_hash, r.content AS content
                ORDER BY s.id ASC
                """,
                {"workspace_id": self.workspace_id},
            )
            for row in src_rows:
                sources_scanned += 1
                discovered.extend(
                    extract_candidates_from_text(
                        source_id=row["source_id"],
                        source_uri=row["uri"],
                        revision_id=row["revision_id"],
                        content_hash=row["content_hash"],
                        content=row["content"] or "",
                        existing_claim_ids=existing_claims,
                        extractor=extractor,
                    )
                )
        else:
            target_inputs = paths if paths else ["."]
            target_files, skipped = collect_discovery_targets(target_inputs, workspace_root=root)
            existing_src_rows = self.store.query(
                """
                MATCH (s:Source)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
                OPTIONAL MATCH (s)-[:HAS_REVISION]->(r:SourceRevision {id: s.active_revision_id})
                RETURN s.id AS id, s.uri AS uri, s.active_revision_id AS rev_id, r.content_hash AS content_hash
                """,
                {"workspace_id": self.workspace_id},
            )
            src_by_uri = {r["uri"]: r for r in existing_src_rows}
            for path in target_files:
                try:
                    sid, resolved, uri, content = resolve_target_file(path, root)
                except Exception as exc:
                    errors.append(f"{path}: {exc}")
                    continue

                sources_scanned += 1
                digest = _sha256(content)
                rev_id: str | None = None
                if not preview:
                    existing_src = src_by_uri.get(uri)
                    eff_sid = existing_src["id"] if existing_src else sid
                    upd = self.register_source(
                        source_id=eff_sid,
                        uri=uri,
                        content=content,
                        title=resolved.name,
                    )
                    sid = eff_sid
                    rev_id = upd.revision_id
                elif uri in src_by_uri:
                    sid = src_by_uri[uri]["id"]
                    rev_id = src_by_uri[uri]["rev_id"] if src_by_uri[uri]["content_hash"] == digest else None

                discovered.extend(
                    extract_candidates_from_text(
                        source_id=sid,
                        source_uri=uri,
                        revision_id=rev_id,
                        content_hash=digest,
                        content=content,
                        existing_claim_ids=existing_claims,
                        extractor=extractor,
                    )
                )

        new_count = 0
        existing_count = 0
        final_candidates: list[DiscoveredCandidate] = []
        now = _utc_now()

        if not preview:
            with self.store.transaction():
                for cand in discovered:
                    prev = stored_by_id.get(cand.candidate_id)
                    if prev:
                        existing_count += 1
                        # Idempotency: preserve accepted/rejected status unless underlying source revision changed
                        if prev["status"] in {"accepted", "rejected"} and prev["content_hash"] == cand.content_hash:
                            final_candidates.append(
                                replace(
                                    cand,
                                    status=prev["status"],
                                    accepted_claim_id=prev.get("accepted_claim_id"),
                                )
                            )
                            continue
                        self.store.execute(
                            """
                            MATCH (cc:ContextCandidate {id: $id})
                            MATCH (r:SourceRevision {id: $rev_id})
                            SET cc.revision_id = $rev_id,
                                cc.content_hash = $content_hash,
                                cc.status = CASE WHEN cc.content_hash = $content_hash THEN cc.status ELSE 'pending' END,
                                cc.statement = $statement,
                                cc.object_value = $object_value,
                                cc.section_hint = $section_hint,
                                cc.evidence_excerpt = $excerpt,
                                cc.proposed_dependencies_json = $deps_json,
                                cc.updated_at = $now
                            MERGE (cc)-[:EVIDENCED_BY]->(r)
                            """,
                            {
                                "id": cand.candidate_id,
                                "rev_id": cand.revision_id,
                                "content_hash": cand.content_hash,
                                "statement": cand.statement,
                                "object_value": cand.object_value,
                                "section_hint": cand.section_hint,
                                "excerpt": cand.evidence_excerpt,
                                "deps_json": json.dumps([d.to_dict() for d in cand.proposed_dependencies]),
                                "now": now,
                            },
                        )
                        final_candidates.append(cand)
                        continue

                    new_count += 1
                    self.store.execute(
                        """
                        MATCH (w:Workspace {id: $workspace_id})
                        MATCH (r:SourceRevision {id: $rev_id})
                        CREATE (cc:ContextCandidate {
                            id: $id,
                            source_id: $source_id,
                            source_uri: $source_uri,
                            revision_id: $rev_id,
                            content_hash: $content_hash,
                            subject: $subject,
                            predicate: $predicate,
                            object_value: $object_value,
                            statement: $statement,
                            kind: $kind,
                            environment: $environment,
                            authority: $authority,
                            proposed_confidence: $confidence,
                            extraction_method: $method,
                            section_hint: $section_hint,
                            evidence_excerpt: $excerpt,
                            proposed_dependencies_json: $deps_json,
                            status: 'pending',
                            accepted_claim_id: null,
                            requires_human_review: $human_review,
                            created_at: $now,
                            updated_at: $now
                        })
                        CREATE (cc)-[:BELONGS_TO]->(w)
                        CREATE (cc)-[:EVIDENCED_BY]->(r)
                        """,
                        {
                            "workspace_id": self.workspace_id,
                            "rev_id": cand.revision_id,
                            "id": cand.candidate_id,
                            "source_id": cand.source_id,
                            "source_uri": cand.source_uri,
                            "content_hash": cand.content_hash,
                            "subject": cand.subject,
                            "predicate": cand.predicate,
                            "object_value": cand.object_value,
                            "statement": cand.statement,
                            "kind": cand.kind,
                            "environment": cand.environment,
                            "authority": cand.authority,
                            "confidence": cand.proposed_confidence,
                            "method": cand.extraction_method,
                            "section_hint": cand.section_hint,
                            "excerpt": cand.evidence_excerpt,
                            "deps_json": json.dumps([d.to_dict() for d in cand.proposed_dependencies]),
                            "human_review": cand.requires_human_review,
                            "now": now,
                        },
                    )
                    final_candidates.append(cand)
        else:
            for cand in discovered:
                prev = stored_by_id.get(cand.candidate_id)
                if prev:
                    existing_count += 1
                    final_candidates.append(
                        replace(
                            cand,
                            status=prev["status"],
                            accepted_claim_id=prev.get("accepted_claim_id"),
                        )
                    )
                else:
                    new_count += 1
                    final_candidates.append(cand)

        limitations = [
            "Discovered candidates and proposed dependencies remain unverified staging proposals until reviewed under a verification policy."
        ]
        if extractor is None:
            limitations.append(
                "Deterministic parser active (Markdown, YAML, JSON, TOML, frontmatter); unstructured narrative prose without markers requires an optional ContextExtractor."
            )

        return DiscoveryReport(
            workspace_root=str(root),
            preview=preview,
            sources_scanned=sources_scanned,
            files_skipped=skipped,
            candidates=final_candidates,
            new_candidates=new_count,
            existing_candidates=existing_count,
            errors=errors,
            limitations=limitations,
        )

    def list_candidates(self, *, status: str | None = "pending") -> list[dict[str, Any]]:
        """List staged context candidates awaiting or having completed review."""
        rows = self.store.query(
            """
            MATCH (cc:ContextCandidate)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            WHERE ($status IS NULL OR cc.status = $status)
            RETURN cc.id AS candidate_id,
                   cc.source_id AS source_id,
                   cc.source_uri AS source_uri,
                   cc.revision_id AS revision_id,
                   cc.content_hash AS content_hash,
                   cc.subject AS subject,
                   cc.predicate AS predicate,
                   cc.object_value AS object_value,
                   cc.statement AS statement,
                   cc.kind AS kind,
                   cc.environment AS environment,
                   cc.authority AS authority,
                   cc.proposed_confidence AS proposed_confidence,
                   cc.extraction_method AS extraction_method,
                   cc.section_hint AS section_hint,
                   cc.evidence_excerpt AS evidence_excerpt,
                   cc.proposed_dependencies_json AS proposed_dependencies_json,
                   cc.status AS status,
                   cc.accepted_claim_id AS accepted_claim_id,
                   cc.requires_human_review AS requires_human_review,
                   cc.reviewed_by AS reviewed_by,
                   cc.reviewed_at AS reviewed_at,
                   cc.rejection_reason AS rejection_reason,
                   cc.created_at AS created_at
            ORDER BY cc.created_at DESC, cc.id ASC
            """,
            {"workspace_id": self.workspace_id, "status": status},
        )
        for row in rows:
            raw_deps = row.pop("proposed_dependencies_json", "[]")
            try:
                row["proposed_dependencies"] = json.loads(raw_deps or "[]")
            except json.JSONDecodeError:
                row["proposed_dependencies"] = []
        return rows

    def update_candidate(
        self,
        candidate_id: str,
        *,
        statement: str | None = None,
        object_value: str | None = None,
        section_hint: str | None = None,
        proposed_dependencies: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Edit a pending candidate statement, value, anchor, or proposed relationships before acceptance."""
        row = self.store.single(
            """
            MATCH (cc:ContextCandidate {id: $id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN cc.id AS id, cc.status AS status, cc.statement AS statement,
                   cc.object_value AS object_value, cc.section_hint AS section_hint,
                   cc.proposed_dependencies_json AS deps_json
            """,
            {"id": candidate_id, "workspace_id": self.workspace_id},
        )
        if not row:
            raise ValueError(f"Unknown candidate '{candidate_id}' in workspace '{self.workspace_id}'.")
        if row["status"] != "pending":
            raise ValueError(f"Cannot edit candidate '{candidate_id}' with status '{row['status']}'.")

        new_stmt = statement.strip() if statement is not None else row["statement"]
        new_obj = object_value.strip() if object_value is not None else row["object_value"]
        if not new_stmt or not new_obj:
            raise ValueError("Candidate statement and object_value must be non-empty.")

        deps_json = row["deps_json"] or "[]"
        if proposed_dependencies is not None:
            normalized: list[dict[str, Any]] = []
            valid_sems = {s.value for s in DependencySemantics}
            for d in proposed_dependencies:
                tid = str(d.get("target_id") or "").strip()
                sem = str(d.get("semantics") or DependencySemantics.REFERENCES.value).strip()
                if not tid or sem not in valid_sems:
                    raise ValueError(f"Invalid proposed dependency entry: {d}")
                normalized.append(
                    {
                        "target_id": tid,
                        "semantics": sem,
                        "origin": str(d.get("origin") or "operator_edit"),
                        "rationale": str(d.get("rationale") or ""),
                        "verified": False,
                    }
                )
            deps_json = json.dumps(normalized)

        now = _utc_now()
        with self.store.transaction():
            self.store.execute(
                """
                MATCH (cc:ContextCandidate {id: $id})
                SET cc.statement = $stmt,
                    cc.object_value = $obj,
                    cc.section_hint = $hint,
                    cc.proposed_dependencies_json = $deps_json,
                    cc.updated_at = $now
                """,
                {
                    "id": candidate_id,
                    "stmt": new_stmt,
                    "obj": new_obj,
                    "hint": section_hint if section_hint is not None else row["section_hint"],
                    "deps_json": deps_json,
                    "now": now,
                },
            )
        return next(
            c for c in self.list_candidates(status=None) if c["candidate_id"] == candidate_id
        )

    def accept_candidate(
        self,
        candidate_id: str,
        *,
        actor: str = "operator",
        verification_policy: str = "strict",
        statement: str | None = None,
        object_value: str | None = None,
        claim_id: str | None = None,
        approve_dependencies: bool = False,
        approved_dependencies: list[DependencySpec] | None = None,
        required_evidence: int = 1,
        as_unverified: bool = False,
    ) -> dict[str, Any]:
        """Promote a reviewed ContextCandidate into the active Relate claim graph."""
        norm_actor = (actor or "").strip()
        if not norm_actor or norm_actor.lower() in {"auto", "ai", "llm", "model", "system", "bot"}:
            raise ValueError("An explicit human or named operator actor identifier is required to accept a candidate.")

        row = self.store.single(
            """
            MATCH (cc:ContextCandidate {id: $id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN cc.id AS id, cc.source_id AS source_id, cc.revision_id AS revision_id,
                   cc.content_hash AS content_hash, cc.extraction_method AS extraction_method,
                   cc.evidence_excerpt AS evidence_excerpt,
                   cc.subject AS subject, cc.predicate AS predicate, cc.object_value AS object_value,
                   cc.statement AS statement, cc.kind AS kind, cc.environment AS environment,
                   cc.authority AS authority, cc.proposed_confidence AS confidence,
                   cc.section_hint AS section_hint, cc.proposed_dependencies_json AS deps_json,
                   cc.status AS status, cc.accepted_claim_id AS accepted_claim_id
            """,
            {"id": candidate_id, "workspace_id": self.workspace_id},
        )
        if not row:
            raise ValueError(f"Unknown candidate '{candidate_id}' in workspace '{self.workspace_id}'.")
        if row["status"] == "rejected":
            raise ValueError(f"Candidate '{candidate_id}' was already rejected.")
        if row["status"] == "accepted" and row["accepted_claim_id"]:
            return {
                "candidate_id": candidate_id,
                "status": "accepted",
                "claim_id": row["accepted_claim_id"],
                "already_accepted": True,
                "skipped_unresolved_targets": [],
            }

        src_row = self.store.single(
            """
            MATCH (s:Source {id: $sid})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            OPTIONAL MATCH (s)-[:HAS_REVISION]->(r:SourceRevision {id: s.active_revision_id})
            RETURN coalesce(s.status, 'available') AS status,
                   s.active_revision_id AS active_rev_id,
                   r.content_hash AS active_hash,
                   r.content AS active_content
            """,
            {"sid": row["source_id"], "workspace_id": self.workspace_id},
        )
        if not as_unverified:
            if not src_row or src_row["status"] != "available" or not src_row["active_rev_id"]:
                raise ValueError(
                    f"Cannot verify candidate '{candidate_id}': source '{row['source_id']}' is unavailable; "
                    "accept with as_unverified=True or restore the source."
                )
            if row.get("content_hash") and src_row["active_hash"] != row["content_hash"]:
                raise ValueError(
                    f"Candidate '{candidate_id}' is stale: source '{row['source_id']}' drifted since extraction. "
                    "Re-run discover to refresh against the active revision."
                )
            excerpt = (row.get("evidence_excerpt") or "").strip()
            active_content = src_row.get("active_content") or ""
            if (row.get("extraction_method") or "").startswith("ai:") and excerpt:
                norm_ex = re.sub(r"\s+", " ", excerpt).lower()
                norm_src = re.sub(r"\s+", " ", active_content).lower()
                if norm_ex not in norm_src:
                    raise ValueError(
                        f"Cannot accept AI candidate '{candidate_id}': evidence excerpt is not grounded in the active source revision."
                    )

        eff_stmt = (statement or row["statement"] or "").strip()
        eff_obj = (object_value or row["object_value"] or "").strip()
        if not eff_stmt or not eff_obj:
            raise ValueError("Candidate statement and object_value must be non-empty.")

        if claim_id is not None:
            target_cid = claim_id.strip()
            if not target_cid:
                raise ValueError("Explicit claim_id cannot be blank.")
            if self.store.single("MATCH (c:Claim {id: $cid}) RETURN c.id AS id", {"cid": target_cid}):
                raise ValueError(f"Claim '{target_cid}' already exists.")
        else:
            target_cid = f"ctx_{row['id'].removeprefix('cand_')}"
            if self.store.single("MATCH (c:Claim {id: $cid}) RETURN c.id AS id", {"cid": target_cid}):
                target_cid = f"{target_cid}_{uuid4().hex[:4]}"

        # Enforce guard: inferred dependencies never become DEPENDS_ON automatically unless explicitly approved
        existing_claim_ids = {
            r["id"]
            for r in self.store.query(
                "MATCH (c:Claim)-[:BELONGS_TO]->(:Workspace {id: $ws}) WHERE NOT c.status IN ['superseded', 'archived'] RETURN c.id AS id",
                {"ws": self.workspace_id},
            )
        }
        dep_specs: list[DependencySpec] = []
        skipped_targets: list[str] = []
        if approved_dependencies is not None:
            for spec in approved_dependencies:
                if spec.target_id == target_cid:
                    raise ValueError(f"Claim '{target_cid}' cannot depend on itself.")
                if spec.target_id in existing_claim_ids:
                    dep_specs.append(spec)
                else:
                    skipped_targets.append(spec.target_id)
        elif approve_dependencies:
            try:
                raw_deps = json.loads(row["deps_json"] or "[]")
            except json.JSONDecodeError:
                raw_deps = []
            for d in raw_deps:
                tid = str(d.get("target_id") or "").strip()
                if tid == target_cid:
                    continue
                sem = DependencySemantics(str(d.get("semantics") or DependencySemantics.REFERENCES.value))
                if tid in existing_claim_ids:
                    dep_specs.append(DependencySpec(tid, sem))
                elif tid:
                    skipped_targets.append(tid)

        eff_req_ev = max(required_evidence, 2) if as_unverified else required_evidence
        is_ai = (row.get("extraction_method") or "").startswith("ai:")
        max_conf = 0.65 if is_ai else 0.75
        eff_auth = AuthorityLevel.DERIVED.value if is_ai else (row["authority"] or AuthorityLevel.SECONDARY.value)
        claim_res = self.remember(
            claim_id=target_cid,
            subject=row["subject"],
            predicate=row["predicate"],
            object_value=eff_obj,
            statement=eff_stmt,
            source_id=row["source_id"],
            kind=row["kind"] or "fact",
            environment=row["environment"] or "production",
            verification_policy=verification_policy,
            depends_on=dep_specs,
            confidence=min(float(row["confidence"] or 0.6), max_conf),
            authority=eff_auth,
            section_hint=row["section_hint"],
            required_evidence=eff_req_ev,
        )

        now = _utc_now()
        with self.store.transaction():
            self.store.execute(
                """
                MATCH (cc:ContextCandidate {id: $id})
                SET cc.status = 'accepted',
                    cc.accepted_claim_id = $cid,
                    cc.reviewed_by = $actor,
                    cc.reviewed_at = $now,
                    cc.updated_at = $now
                """,
                {"id": candidate_id, "cid": target_cid, "actor": actor, "now": now},
            )

        return {
            "candidate_id": candidate_id,
            "status": "accepted",
            "claim_id": target_cid,
            "claim_status": claim_res["status"],
            "approved_dependencies": [{"target_id": d.target_id, "semantics": d.semantics.value} for d in dep_specs],
            "skipped_unresolved_targets": skipped_targets,
        }

    def reject_candidate(
        self,
        candidate_id: str,
        *,
        actor: str = "operator",
        reason: str = "Rejected during review",
    ) -> dict[str, Any]:
        """Reject a discovered candidate so repeated scans do not re-surface it for the same source hash."""
        row = self.store.single(
            """
            MATCH (cc:ContextCandidate {id: $id})-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
            RETURN cc.id AS id, cc.status AS status
            """,
            {"id": candidate_id, "workspace_id": self.workspace_id},
        )
        if not row:
            raise ValueError(f"Unknown candidate '{candidate_id}' in workspace '{self.workspace_id}'.")
        if row["status"] == "accepted":
            raise ValueError(f"Candidate '{candidate_id}' has already been accepted into a Claim.")
        now = _utc_now()
        with self.store.transaction():
            self.store.execute(
                """
                MATCH (cc:ContextCandidate {id: $id})
                SET cc.status = 'rejected',
                    cc.rejection_reason = $reason,
                    cc.reviewed_by = $actor,
                    cc.reviewed_at = $now,
                    cc.updated_at = $now
                """,
                {"id": candidate_id, "reason": reason, "actor": actor, "now": now},
            )
        return {"candidate_id": candidate_id, "status": "rejected", "reviewed_by": actor, "reason": reason}

    def assurance(self) -> AssuranceReport:
        """Run deterministic coverage diagnostics exposing structural gaps inside the context graph."""
        return run_assurance_diagnostics(self.store, self.workspace_id, extract_sections)

    def propose_repair(
        self,
        claim_id: str,
        *,
        extractor: ContextExtractor | None = None,
    ) -> dict[str, Any]:
        """Generate a non-binding repair preview with revision diff and downstream impact analysis."""
        inspected = self.inspect(claim_id)
        if inspected["kind"] != "claim":
            raise ValueError(f"Target '{claim_id}' is not a claim.")

        rec = inspected["record"]
        ev_list = inspected.get("evidence") or []
        source_id = ev_list[0]["source_id"] if ev_list else None
        section_hint = ev_list[0].get("section_hint") if ev_list else None

        revision_diff = ""
        old_rev_id = None
        new_rev_id = None
        proposed_statement: str | None = None
        proposed_object_value: str | None = None
        proposal_method = "human_review_required"
        proposal_confidence = 0.0
        requires_human_review = True
        explanation = "Manual human review is required to supply a verified replacement statement."

        if source_id:
            hist = self.list_source_revisions(source_id)
            revs = hist["revisions"]
            src_meta = hist["source"]
            active_rev = next((r for r in revs if r["is_active"]), revs[0] if revs else None)
            prior_rev = next(
                (r for r in revs if active_rev and r["revision_id"] != active_rev["revision_id"]),
                None,
            )
            if active_rev:
                new_rev_id = active_rev["revision_id"]
                old_rev_id = prior_rev["revision_id"] if prior_rev else active_rev["revision_id"]
                old_lines = (prior_rev["content"] or "").splitlines() if prior_rev else []
                new_lines = (active_rev["content"] or "").splitlines()
                revision_diff = "\n".join(
                    difflib.unified_diff(
                        old_lines,
                        new_lines,
                        fromfile=f"{source_id}:{old_rev_id}",
                        tofile=f"{source_id}:{new_rev_id}",
                        lineterm="",
                    )
                )[:2400]

                if src_meta["status"] == "available":
                    cands = extract_candidates_from_text(
                        source_id=source_id,
                        source_uri=src_meta["uri"],
                        revision_id=new_rev_id,
                        content_hash=active_rev["content_hash"],
                        content=active_rev["content"] or "",
                    )
                    # Deterministic match by exact section+predicate, predicate, or single section entry
                    exact_matches = [
                        c
                        for c in cands
                        if c.subject == rec["subject"]
                        and c.predicate == rec["predicate"]
                        and (c.object_value != rec["object_value"] or c.statement != rec["statement"])
                    ]
                    section_matches = [
                        c
                        for c in cands
                        if section_hint and c.section_hint == section_hint and c.statement != rec["statement"]
                    ]
                    chosen = None
                    if len(exact_matches) == 1:
                        chosen = exact_matches[0]
                        proposal_method = "deterministic_structured_match"
                    elif len(section_matches) == 1:
                        chosen = section_matches[0]
                        proposal_method = "deterministic_section_match"

                    if chosen is not None:
                        proposed_statement = chosen.statement
                        proposed_object_value = chosen.object_value
                        proposal_confidence = chosen.proposed_confidence
                        requires_human_review = False
                        explanation = (
                            f"Matched updated revision {new_rev_id} ({proposal_method}); review downstream impact before committing."
                        )
                    elif extractor is not None:
                        ai_cands = extract_candidates_from_text(
                            source_id=source_id,
                            source_uri=src_meta["uri"],
                            revision_id=new_rev_id,
                            content_hash=active_rev["content_hash"],
                            content=active_rev["content"] or "",
                            extractor=extractor,
                        )
                        ai_only = [c for c in ai_cands if c.extraction_method.startswith("ai:")]
                        if ai_only:
                            top = ai_only[0]
                            proposed_statement = top.statement
                            proposed_object_value = top.object_value
                            proposal_method = top.extraction_method
                            proposal_confidence = top.proposed_confidence
                            requires_human_review = True
                            explanation = (
                                f"Grounded AI proposal generated from {new_rev_id}; explicit human confirmation required."
                            )

        downstream = self.store.query(
            """
            MATCH p = (down:Claim)-[:DEPENDS_ON*1..8]->(c:Claim {id: $cid})
            WHERE NOT down.status IN ['superseded', 'archived']
              AND ALL(r IN relationships(p) WHERE coalesce(r.semantics, 'requires') <> 'references')
            RETURN DISTINCT down.id AS id, down.status AS status,
                            down.statement AS statement, length(p) AS depth
            ORDER BY depth ASC, down.id ASC
            """,
            {"cid": claim_id},
        )
        unaffected_refs = [
            d
            for d in (inspected.get("downstream_dependents") or [])
            if (d.get("semantics") or "") == DependencySemantics.REFERENCES.value
        ]
        affected_chain_ids = [claim_id, *[d["id"] for d in downstream]]
        decisions = self.store.query(
            """
            MATCH (d:Decision)-[u:USED_CONTEXT]->(c:Claim)
            WHERE c.id IN $ids AND coalesce(u.historical, false) = false
            RETURN DISTINCT d.id AS id, d.summary AS summary,
                            d.execution_status AS execution_status,
                            d.integrity_status AS integrity_status
            ORDER BY d.id ASC
            """,
            {"ids": affected_chain_ids},
        )
        proposed_decisions = [d["id"] for d in decisions if d["execution_status"] != DecisionStatus.EXECUTED.value]
        executed_decisions = [d["id"] for d in decisions if d["execution_status"] == DecisionStatus.EXECUTED.value]

        return {
            "claim_id": claim_id,
            "current_status": rec["status"],
            "current_statement": rec["statement"],
            "current_object_value": rec["object_value"],
            "source_id": source_id,
            "section_hint": section_hint,
            "previous_revision_id": old_rev_id,
            "active_revision_id": new_rev_id,
            "revision_diff": revision_diff,
            "proposed_statement": proposed_statement,
            "proposed_object_value": proposed_object_value,
            "proposal_method": proposal_method,
            "proposal_confidence": proposal_confidence,
            "requires_human_review": requires_human_review,
            "explanation": explanation,
            "downstream_dependents": downstream,
            "unaffected_reference_dependents": unaffected_refs,
            "proposed_decisions_recoverable": proposed_decisions,
            "executed_decisions_requiring_remediation": executed_decisions,
            "policy_notice": (
                "Committing a claim repair creates a superseding Claim revision and preserves history. "
                "Executed decisions linked to this claim remain remediation_required until explicitly remediated."
            ),
        }
