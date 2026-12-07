"""Reval Assurance: deterministic coverage & structural integrity diagnostics."""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from typing import Any

from reval.graph import RelateStore

COMPLETENESS_WARNING = (
    "Assurance diagnostics evaluate structural coverage observable inside the Relate graph "
    "(evidence links, section anchors, dependency/decision attachment, open conflicts, and staged candidates). "
    "Zero reported gaps does not guarantee the absence of undocumented external dependencies or unmodeled domain constraints."
)


@dataclass(frozen=True)
class AssuranceGap:
    """Single actionable coverage or integrity gap observed in the Relate graph."""

    gap_id: str
    category: str
    severity: str
    target_id: str
    target_kind: str
    explanation: str
    suggested_action: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AssuranceReport:
    """Workspace coverage diagnostics report clearly separating observed checks from completeness."""

    workspace_id: str
    observed_metrics: dict[str, Any]
    gaps_by_category: dict[str, int]
    gaps: list[AssuranceGap] = field(default_factory=list)
    suggested_tasks: list[str] = field(default_factory=list)
    completeness_warning: str = COMPLETENESS_WARNING

    def to_dict(self) -> dict[str, Any]:
        return {
            "workspace_id": self.workspace_id,
            "observed_metrics": self.observed_metrics,
            "gaps_by_category": self.gaps_by_category,
            "gaps": [g.to_dict() for g in self.gaps],
            "suggested_tasks": self.suggested_tasks,
            "completeness_warning": self.completeness_warning,
        }


def run_assurance_diagnostics(
    store: RelateStore,
    workspace_id: str,
    extract_sections_fn: Any,
) -> AssuranceReport:
    """Run deterministic graph coverage diagnostics across claims, sources, decisions, and candidates."""
    gaps: list[AssuranceGap] = []
    categories = [
        "insufficient_evidence",
        "orphaned_context",
        "missing_source_revisions",
        "unverified_dependency_candidates",
        "decisions_without_context",
        "unresolved_contradictions",
        "sources_incomplete_anchors",
        "unassessable_integrity",
    ]
    counts: dict[str, int] = {cat: 0 for cat in categories}
    seen_gap_keys: set[tuple[str, str]] = set()

    def _add(
        *,
        category: str,
        severity: str,
        target_id: str,
        target_kind: str,
        explanation: str,
        suggested_action: str,
    ) -> None:
        if (category, target_id) in seen_gap_keys:
            return
        seen_gap_keys.add((category, target_id))
        counts[category] = counts.get(category, 0) + 1
        gaps.append(
            AssuranceGap(
                gap_id=f"gap_{category}_{target_id}",
                category=category,
                severity=severity,
                target_id=target_id,
                target_kind=target_kind,
                explanation=explanation,
                suggested_action=suggested_action,
            )
        )

    # 1. Fetch active claims
    claim_rows = store.query(
        """
        MATCH (c:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
        WHERE NOT c.status IN ['superseded', 'archived']
        RETURN c.id AS id,
               c.status AS status,
               c.subject AS subject,
               c.predicate AS predicate,
               c.environment AS environment,
               coalesce(c.required_evidence, 1) AS required_evidence
        ORDER BY c.id ASC
        """,
        {"workspace_id": workspace_id},
    )

    ev_rows = store.query(
        """
        MATCH (c:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
        WHERE NOT c.status IN ['superseded', 'archived']
        MATCH (c)-[:SUPPORTED_BY]->(ev:Evidence)
        OPTIONAL MATCH (ev)-[:DERIVED_FROM|VERIFIED_AGAINST]->(r:SourceRevision)<-[:HAS_REVISION]-(s:Source)
        RETURN c.id AS claim_id,
               ev.id AS evidence_id,
               ev.section_hint AS section_hint,
               s.id AS source_id,
               coalesce(s.status, 'available') AS source_status,
               s.active_revision_id AS active_rev_id,
               r.id AS rev_id
        """,
        {"workspace_id": workspace_id},
    )
    ev_ids_by_claim: dict[str, set[str]] = defaultdict(set)
    active_sources_by_claim: dict[str, set[str]] = defaultdict(set)
    hints_by_claim: dict[str, set[str]] = defaultdict(set)
    claims_per_source: dict[str, set[str]] = defaultdict(set)
    unanchored_claims_per_source: dict[str, set[str]] = defaultdict(set)

    for row in ev_rows:
        cid = row["claim_id"]
        ev_ids_by_claim[cid].add(row["evidence_id"])
        hint = (row.get("section_hint") or "").strip()
        if hint:
            hints_by_claim[cid].add(hint)
        sid = row.get("source_id")
        if sid:
            claims_per_source[sid].add(cid)
            if not hint:
                unanchored_claims_per_source[sid].add(cid)
            if row["source_status"] == "available" and row["rev_id"] and row["rev_id"] == row["active_rev_id"]:
                active_sources_by_claim[cid].add(sid)

    dep_out_rows = store.query(
        """
        MATCH (c:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
        WHERE NOT c.status IN ['superseded', 'archived']
        MATCH (c)-[r:DEPENDS_ON]->(up:Claim)
        RETURN c.id AS claim_id,
               up.id AS up_id,
               up.status AS up_status,
               coalesce(r.semantics, 'requires') AS semantics
        """,
        {"workspace_id": workspace_id},
    )
    dep_in_rows = store.query(
        """
        MATCH (c:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
        WHERE NOT c.status IN ['superseded', 'archived']
        MATCH (down:Claim)-[:DEPENDS_ON]->(c)
        RETURN c.id AS claim_id, count(DISTINCT down) AS n
        """,
        {"workspace_id": workspace_id},
    )
    out_deps_count: dict[str, int] = defaultdict(int)
    non_verified_upstreams: dict[str, list[str]] = defaultdict(list)
    for row in dep_out_rows:
        cid = row["claim_id"]
        out_deps_count[cid] += 1
        if row["semantics"] != "references" and row["up_status"] != "verified":
            non_verified_upstreams[cid].append(row["up_id"])
    in_deps_count = {row["claim_id"]: int(row["n"]) for row in dep_in_rows}

    used_rows = store.query(
        """
        MATCH (d:Decision)-[u:USED_CONTEXT]->(c:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
        RETURN d.id AS decision_id, c.id AS claim_id, coalesce(u.historical, false) AS historical
        """,
        {"workspace_id": workspace_id},
    )
    active_decision_links: dict[str, int] = defaultdict(int)
    decisions_with_any_ctx: set[str] = set()
    for row in used_rows:
        decisions_with_any_ctx.add(row["decision_id"])
        if not row["historical"]:
            active_decision_links[row["claim_id"]] += 1

    claims_with_sections = 0
    claims_with_deps = 0
    verified_claims = 0
    for row in claim_rows:
        cid = row["id"]
        status = row["status"]
        if status == "verified":
            verified_claims += 1
        if hints_by_claim.get(cid):
            claims_with_sections += 1
        out_n = out_deps_count.get(cid, 0)
        in_n = in_deps_count.get(cid, 0)
        dec_n = active_decision_links.get(cid, 0)
        if out_n > 0 or in_n > 0:
            claims_with_deps += 1

        ev_count = len(ev_ids_by_claim.get(cid, ()))
        active_srcs = active_sources_by_claim.get(cid, set())
        req_ev = int(row["required_evidence"] or 1)

        if status != "invalid":
            if ev_count == 0:
                _add(
                    category="insufficient_evidence",
                    severity="high",
                    target_id=cid,
                    target_kind="claim",
                    explanation=f"Claim '{cid}' has no SUPPORTED_BY evidence linking it to a SourceRevision.",
                    suggested_action=f"Inspect or replace '{cid}' with backed source evidence via `reval repair {cid}`.",
                )
            elif len(active_srcs) < req_ev:
                _add(
                    category="insufficient_evidence",
                    severity="high" if status == "verified" else "medium",
                    target_id=cid,
                    target_kind="claim",
                    explanation=(
                        f"Claim '{cid}' requires {req_ev} active available evidence source(s), "
                        f"found {len(active_srcs)} matching current source revisions."
                    ),
                    suggested_action=f"Run `reval inspect {cid}` and supply corroborating or repaired evidence.",
                )

            if ev_count > 0 and len(active_srcs) == 0:
                _add(
                    category="missing_source_revisions",
                    severity="medium",
                    target_id=cid,
                    target_kind="claim",
                    explanation=f"Claim '{cid}' is not backed by any active available SourceRevision.",
                    suggested_action=f"Preview repair impact via `reval repair {cid} --preview`.",
                )

        if out_n == 0 and in_n == 0 and dec_n == 0:
            _add(
                category="orphaned_context",
                severity="low",
                target_id=cid,
                target_kind="claim",
                explanation=f"Claim '{cid}' has no DEPENDS_ON dependency edges and no active USED_CONTEXT decision links.",
                suggested_action=f"Connect dependencies for '{cid}', link it to a decision, or archive if unused.",
            )

        bad_up = sorted(set(non_verified_upstreams.get(cid, [])))
        if status in {"unverified", "revalidating"} or (status != "invalid" and (len(active_srcs) == 0 or bad_up)):
            reasons: list[str] = []
            if status in {"unverified", "revalidating"}:
                reasons.append(f"lifecycle status is '{status}'")
            if len(active_srcs) == 0:
                reasons.append("no active available source revision")
            if bad_up:
                reasons.append(f"propagating upstream dependencies {bad_up} are non-verified")
            _add(
                category="unassessable_integrity",
                severity="high" if status in {"verified", "revalidating"} else "medium",
                target_id=cid,
                target_kind="claim",
                explanation=f"Integrity of '{cid}' cannot currently be established: {'; '.join(reasons)}.",
                suggested_action=f"Run `reval check {cid}` or `reval inspect {cid}` and resolve blocking upstream items.",
            )

    # 2. Sources: missing/unavailable revisions & incomplete section anchors
    source_rows = store.query(
        """
        MATCH (s:Source)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
        OPTIONAL MATCH (s)-[:HAS_REVISION]->(r:SourceRevision {id: s.active_revision_id})
        RETURN s.id AS id,
               coalesce(s.status, 'available') AS status,
               s.unavailable_reason AS unavailable_reason,
               s.active_revision_id AS active_rev_id,
               r.content AS active_content
        ORDER BY s.id ASC
        """,
        {"workspace_id": workspace_id},
    )

    available_sources = 0
    sources_with_sections = 0
    sources_fully_anchored = 0
    for row in source_rows:
        sid = row["id"]
        if row["status"] == "available":
            available_sources += 1
        if row["status"] == "unavailable" or not row["active_rev_id"]:
            _add(
                category="missing_source_revisions",
                severity="high",
                target_id=sid,
                target_kind="source",
                explanation=row["unavailable_reason"] or f"Source '{sid}' is unavailable or lacks an active revision.",
                suggested_action=f"Restore source '{sid}' on disk and run `reval sync` or `reval source-add {sid} <path>`.",
            )
            continue

        content = row["active_content"] or ""
        sections = extract_sections_fn(content)
        linked_cnt = len(claims_per_source.get(sid, ()))
        unanchored_cnt = len(unanchored_claims_per_source.get(sid, ()))
        if sections:
            sources_with_sections += 1
            if linked_cnt == 0 or unanchored_cnt > 0:
                msg = (
                    f"Source '{sid}' defines {len(sections)} structured section(s) but has zero linked active claims."
                    if linked_cnt == 0
                    else (
                        f"Source '{sid}' defines {len(sections)} section(s), yet {unanchored_cnt}/{linked_cnt} "
                        f"claim(s) lack section_hint anchors (source edits conservatively invalidate whole file)."
                    )
                )
                _add(
                    category="sources_incomplete_anchors",
                    severity="low" if linked_cnt == 0 else "medium",
                    target_id=sid,
                    target_kind="source",
                    explanation=msg,
                    suggested_action=f"Run `reval discover --from-sources --preview` to review section-anchored candidates for '{sid}'.",
                )
            else:
                sources_fully_anchored += 1

    # 3. Unresolved contradictions
    conflict_rows = store.query(
        """
        MATCH (c:Claim)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
        WHERE c.status = 'disputed'
           OR EXISTS { MATCH (c)-[rel:CONTRADICTED_BY]->(:Claim) WHERE coalesce(rel.resolved, false) = false }
        RETURN DISTINCT c.id AS id, c.subject AS subject, c.predicate AS predicate, c.environment AS env
        ORDER BY c.id ASC
        """,
        {"workspace_id": workspace_id},
    )
    for row in conflict_rows:
        cid = row["id"]
        _add(
            category="unresolved_contradictions",
            severity="high",
            target_id=cid,
            target_kind="claim",
            explanation=f"Claim '{cid}' ({row['subject']}.{row['predicate']} in {row['env']}) has unresolved contradiction(s).",
            suggested_action=f"Resolve dispute via `reval resolve-dispute {cid} --actor <name> --note \"...\"`.",
        )

    # 4. Decisions without context inputs
    dec_rows = store.query(
        """
        MATCH (d:Decision)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
        RETURN d.id AS id, coalesce(d.execution_status, 'proposed') AS execution_status
        ORDER BY d.id ASC
        """,
        {"workspace_id": workspace_id},
    )
    decisions_with_context = 0
    for row in dec_rows:
        did = row["id"]
        if did in decisions_with_any_ctx:
            decisions_with_context += 1
        else:
            _add(
                category="decisions_without_context",
                severity="high" if row["execution_status"] == "executed" else "medium",
                target_id=did,
                target_kind="decision",
                explanation=f"Decision '{did}' ({row['execution_status']}) was recorded without any USED_CONTEXT claim inputs.",
                suggested_action=f"Attach supporting claims to '{did}' so source drift automatically flags downstream impact.",
            )

    # 5. Staged ContextCandidate nodes awaiting dependency/evidence verification
    cand_rows = store.query(
        """
        MATCH (cc:ContextCandidate)-[:BELONGS_TO]->(:Workspace {id: $workspace_id})
        WHERE cc.status = 'pending'
        RETURN cc.id AS id, cc.source_id AS source_id, cc.proposed_dependencies_json AS deps_json,
               cc.extraction_method AS extraction_method
        ORDER BY cc.id ASC
        """,
        {"workspace_id": workspace_id},
    )
    for row in cand_rows:
        try:
            raw_deps = json.loads(row["deps_json"] or "[]")
        except json.JSONDecodeError:
            raw_deps = []
        if raw_deps or str(row.get("extraction_method") or "").startswith("ai:"):
            _add(
                category="unverified_dependency_candidates",
                severity="medium",
                target_id=row["id"],
                target_kind="candidate",
                explanation=(
                    f"Pending candidate '{row['id']}' from '{row['source_id']}' holds {len(raw_deps)} "
                    f"unverified dependency proposal(s) ({row.get('extraction_method')})."
                ),
                suggested_action=f"Review and approve or reject '{row['id']}' via `reval candidates` or Studio Discover tab.",
            )

    observed_metrics = {
        "active_claims": len(claim_rows),
        "verified_claims": verified_claims,
        "claims_with_section_anchors": claims_with_sections,
        "claims_with_dependencies": claims_with_deps,
        "total_sources": len(source_rows),
        "available_sources": available_sources,
        "sources_with_sections": sources_with_sections,
        "sources_fully_anchored": sources_fully_anchored,
        "total_decisions": len(dec_rows),
        "decisions_with_context": decisions_with_context,
        "pending_candidates": len(cand_rows),
        "total_gaps": len(gaps),
        "high_severity_gaps": sum(1 for g in gaps if g.severity == "high"),
    }

    suggested_tasks = list(dict.fromkeys(g.suggested_action for g in gaps))[:12]

    return AssuranceReport(
        workspace_id=workspace_id,
        observed_metrics=observed_metrics,
        gaps_by_category=counts,
        gaps=gaps,
        suggested_tasks=suggested_tasks,
    )
