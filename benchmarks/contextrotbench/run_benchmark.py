"""Reproducible ContextRotBench evaluation suite comparing Naive, Full Refresh, and Reval."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import math
import os
import platform
import statistics
import subprocess
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

from reval import AuthorityLevel, DependencySemantics, DependencySpec, RetrievalPolicy, Reval

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass
class StrategyResult:
    scenario: str
    strategy: str
    repeats: int
    total_claims: int
    ground_truth_affected: int
    truly_unaffected: int
    returned_count: int
    flagged_for_review: int
    preserved_safe: int
    tp: int
    fp: int
    fn: int
    tn: int
    stale_exposure_rate: float
    invalidation_precision: float
    invalidation_recall: float
    repair_amplification: float
    context_availability: float
    median_latency_ms: float
    p95_latency_ms: float
    per_trial_correctness_consistent: bool
    trial_latencies_ms: list[float]


@dataclass
class ScenarioSetup:
    name: str
    description: str
    all_claim_ids: set[str]
    ground_truth_affected: set[str]
    retrieval_query: str
    run_drift: Callable[[Reval], None]


def _p95(samples: list[float]) -> float:
    if not samples:
        return 0.0
    ordered = sorted(samples)
    idx = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return ordered[idx]


def _score_strategy(
    *,
    scenario: str,
    strategy: str,
    repeats: int,
    all_claim_ids: set[str],
    ground_truth_affected: set[str],
    flagged_ids: set[str],
    returned_ids: set[str],
    latencies_ms: list[float],
) -> StrategyResult:
    total = len(all_claim_ids)
    truly_unaffected = all_claim_ids - ground_truth_affected

    tp = len(flagged_ids & ground_truth_affected)
    fp = len(flagged_ids - ground_truth_affected)
    fn = len(ground_truth_affected - flagged_ids)
    tn = len(truly_unaffected - flagged_ids)

    exposed_stale = len(returned_ids & ground_truth_affected)
    returned_safe = returned_ids & truly_unaffected

    stale_exposure_rate = exposed_stale / max(len(returned_ids), 1)
    precision = tp / (tp + fp) if (tp + fp) > 0 else (1.0 if fn == 0 else 0.0)
    recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    repair_amp = fp / max(len(truly_unaffected), 1)
    context_avail = len(returned_safe) / max(len(truly_unaffected), 1)

    return StrategyResult(
        scenario=scenario,
        strategy=strategy,
        repeats=repeats,
        total_claims=total,
        ground_truth_affected=len(ground_truth_affected),
        truly_unaffected=len(truly_unaffected),
        returned_count=len(returned_ids),
        flagged_for_review=len(flagged_ids),
        preserved_safe=len(returned_safe),
        tp=tp,
        fp=fp,
        fn=fn,
        tn=tn,
        stale_exposure_rate=round(stale_exposure_rate, 4),
        invalidation_precision=round(precision, 4),
        invalidation_recall=round(recall, 4),
        repair_amplification=round(repair_amp, 4),
        context_availability=round(context_avail, 4),
        median_latency_ms=round(statistics.median(latencies_ms), 2),
        p95_latency_ms=round(_p95(latencies_ms), 2),
        per_trial_correctness_consistent=True,
        trial_latencies_ms=[round(sample, 2) for sample in latencies_ms],
    )


def _setup_linear_chains(rv: Reval) -> ScenarioSetup:
    for idx in range(4):
        rv.register_source(
            f"lin_src_{idx}",
            f"./docs/lin_{idx}.md",
            f"## Core\nService {idx} uses v1.\n\n## Ops\nRunbook {idx} steady.\n",
        )
    all_ids: set[str] = set()
    for idx in range(4):
        root = f"lin_{idx}_c0"
        ops = f"lin_{idx}_ops"
        hop1 = f"lin_{idx}_c1"
        hop2 = f"lin_{idx}_c2"
        rv.remember(
            claim_id=root,
            subject=f"lin_{idx}",
            predicate="mode",
            object_value="v1",
            statement=f"Bench lin_{idx} root spec v1.",
            source_id=f"lin_src_{idx}",
            section_hint="Core",
        )
        rv.remember(
            claim_id=ops,
            subject=f"lin_{idx}",
            predicate="ops",
            object_value="steady",
            statement=f"Bench lin_{idx} unchanged ops note.",
            source_id=f"lin_src_{idx}",
            section_hint="Ops",
        )
        rv.remember(
            claim_id=hop1,
            subject=f"lin_{idx}",
            predicate="layer1",
            object_value="v1",
            statement=f"Bench lin_{idx} layer1 derived.",
            source_id=f"lin_src_{(idx + 1) % 4}",
            section_hint="Ops",
            depends_on=[DependencySpec(root, DependencySemantics.DERIVED_FROM)],
        )
        rv.remember(
            claim_id=hop2,
            subject=f"lin_{idx}",
            predicate="layer2",
            object_value="v1",
            statement=f"Bench lin_{idx} layer2 requires layer1.",
            source_id=f"lin_src_{(idx + 2) % 4}",
            section_hint="Ops",
            depends_on=[DependencySpec(hop1, DependencySemantics.REQUIRES)],
        )
        all_ids.update({root, ops, hop1, hop2})

    return ScenarioSetup(
        name="linear_chains",
        description="Multi-hop propagating requires/derived_from chains with section-isolated siblings.",
        all_claim_ids=all_ids,
        ground_truth_affected={"lin_0_c0", "lin_0_c1", "lin_0_c2"},
        retrieval_query="Bench lin_",
        run_drift=lambda eng: eng.register_source(
            "lin_src_0",
            "./docs/lin_0.md",
            "## Core\nService 0 upgraded to v2.\n\n## Ops\nRunbook 0 steady.\n",
        ),
    )


def _setup_diamond_dependencies(rv: Reval) -> ScenarioSetup:
    rv.register_source("dia_s0", "./docs/dia_0.md", "Root protocol v1")
    rv.register_source("dia_s1", "./docs/dia_1.md", "Control branch v1")
    for cid, sid, stmt, deps in [
        ("dia_root", "dia_s0", "Bench dia root spec v1.", []),
        ("dia_left", "dia_s1", "Bench dia left branch.", [DependencySpec("dia_root", DependencySemantics.DERIVED_FROM)]),
        ("dia_right", "dia_s1", "Bench dia right branch.", [DependencySpec("dia_root", DependencySemantics.CONSTRAINED_BY)]),
        (
            "dia_join",
            "dia_s1",
            "Bench dia converged gateway.",
            [
                DependencySpec("dia_left", DependencySemantics.REQUIRES),
                DependencySpec("dia_right", DependencySemantics.REQUIRES),
            ],
        ),
        ("dia_ref", "dia_s1", "Bench dia citation only.", [DependencySpec("dia_root", DependencySemantics.REFERENCES)]),
        ("dia_ctrl", "dia_s1", "Bench dia unrelated control claim.", []),
    ]:
        rv.remember(
            claim_id=cid,
            subject=cid,
            predicate="state",
            object_value="v1",
            statement=stmt,
            source_id=sid,
            depends_on=deps,
        )
    return ScenarioSetup(
        name="diamond_dependencies",
        description="Convergent diamond DAG mixed with informational references and independent controls.",
        all_claim_ids={"dia_root", "dia_left", "dia_right", "dia_join", "dia_ref", "dia_ctrl"},
        ground_truth_affected={"dia_root", "dia_left", "dia_right", "dia_join"},
        retrieval_query="Bench dia",
        run_drift=lambda eng: eng.register_source("dia_s0", "./docs/dia_0.md", "Root protocol v2"),
    )


def _setup_cyclic_graphs(rv: Reval) -> ScenarioSetup:
    rv.register_source("cyc_s0", "./docs/cyc_0.md", "Cluster A v1")
    rv.register_source("cyc_s1", "./docs/cyc_1.md", "Cluster B v1")
    rv.remember(claim_id="cyc_a", subject="cyc_a", predicate="p", object_value="1", statement="Bench cyc A.", source_id="cyc_s0")
    rv.remember(
        claim_id="cyc_b",
        subject="cyc_b",
        predicate="p",
        object_value="1",
        statement="Bench cyc B.",
        source_id="cyc_s1",
        depends_on=[DependencySpec("cyc_a", DependencySemantics.REQUIRES)],
    )
    rv.store.execute(
        "MATCH (a:Claim {id: 'cyc_a'}), (b:Claim {id: 'cyc_b'}) CREATE (a)-[:DEPENDS_ON {semantics: 'requires'}]->(b)"
    )
    rv.remember(
        claim_id="cyc_down",
        subject="cyc_down",
        predicate="p",
        object_value="1",
        statement="Bench cyc downstream.",
        source_id="cyc_s1",
        depends_on=[DependencySpec("cyc_b", DependencySemantics.DERIVED_FROM)],
    )
    rv.remember(
        claim_id="cyc_ref",
        subject="cyc_ref",
        predicate="p",
        object_value="1",
        statement="Bench cyc doc ref.",
        source_id="cyc_s1",
        depends_on=[DependencySpec("cyc_a", DependencySemantics.REFERENCES)],
    )
    return ScenarioSetup(
        name="cyclic_graphs",
        description="Mutually recursive claims (A <-> B) bounded without infinite traversal.",
        all_claim_ids={"cyc_a", "cyc_b", "cyc_down", "cyc_ref"},
        ground_truth_affected={"cyc_a", "cyc_b", "cyc_down"},
        retrieval_query="Bench cyc",
        run_drift=lambda eng: eng.register_source("cyc_s0", "./docs/cyc_0.md", "Cluster A v2"),
    )


def _setup_independent_supports(rv: Reval) -> ScenarioSetup:
    rv.register_source("sup_s_primary", "./docs/sup_p.md", "Primary signal v1")
    rv.register_source("sup_s_backup", "./docs/sup_b.md", "Backup signal v1")
    rv.register_source("sup_s_host", "./docs/sup_h.md", "Host notes v1")

    rv.remember(claim_id="sup_p", subject="sup_p", predicate="p", object_value="1", statement="Bench sup primary.", source_id="sup_s_primary")
    rv.remember(claim_id="sup_b", subject="sup_b", predicate="p", object_value="1", statement="Bench sup backup.", source_id="sup_s_backup")
    rv.remember(
        claim_id="sup_resilient",
        subject="sup_res",
        predicate="p",
        object_value="1",
        statement="Bench sup resilient claim with backup support.",
        source_id="sup_s_primary",
        depends_on=[
            DependencySpec("sup_p", DependencySemantics.SUPPORTS),
            DependencySpec("sup_b", DependencySemantics.SUPPORTS),
        ],
    )
    rv.remember(
        claim_id="sup_fragile",
        subject="sup_frag",
        predicate="p",
        object_value="1",
        statement="Bench sup fragile claim lacking backup.",
        source_id="sup_s_primary",
        depends_on=[DependencySpec("sup_p", DependencySemantics.SUPPORTS)],
    )
    rv.remember(claim_id="sup_ctrl", subject="sup_ctrl", predicate="p", object_value="1", statement="Bench sup unrelated.", source_id="sup_s_host")

    return ScenarioSetup(
        name="independent_supports",
        description="Contrast claim losing its sole support vs resilient claim retaining verified backup support.",
        all_claim_ids={"sup_p", "sup_b", "sup_resilient", "sup_fragile", "sup_ctrl"},
        ground_truth_affected={"sup_p", "sup_fragile"},
        retrieval_query="Bench sup",
        run_drift=lambda eng: eng.register_source("sup_s_primary", "./docs/sup_p.md", "Primary signal v2"),
    )


def _setup_non_propagating_references(rv: Reval) -> ScenarioSetup:
    rv.register_source("ref_s0", "./docs/ref_0.md", "Spec v1")
    rv.register_source("ref_s1", "./docs/ref_1.md", "Docs v1")
    rv.remember(claim_id="ref_root", subject="ref_root", predicate="p", object_value="1", statement="Bench ref root.", source_id="ref_s0")
    rv.remember(
        claim_id="ref_cite_only",
        subject="ref_c",
        predicate="p",
        object_value="1",
        statement="Bench ref cited overview.",
        source_id="ref_s1",
        depends_on=[DependencySpec("ref_root", DependencySemantics.REFERENCES)],
    )
    rv.remember(
        claim_id="ref_after_ref",
        subject="ref_ar",
        predicate="p",
        object_value="1",
        statement="Bench ref derived from cited overview.",
        source_id="ref_s1",
        depends_on=[DependencySpec("ref_cite_only", DependencySemantics.DERIVED_FROM)],
    )
    rv.remember(
        claim_id="ref_constrained",
        subject="ref_con",
        predicate="p",
        object_value="1",
        statement="Bench ref directly constrained.",
        source_id="ref_s1",
        depends_on=[DependencySpec("ref_root", DependencySemantics.CONSTRAINED_BY)],
    )
    return ScenarioSetup(
        name="non_propagating_references",
        description="Cites via references isolate downstream subgraphs while constrained_by propagates.",
        all_claim_ids={"ref_root", "ref_cite_only", "ref_after_ref", "ref_constrained"},
        ground_truth_affected={"ref_root", "ref_constrained"},
        retrieval_query="Bench ref",
        run_drift=lambda eng: eng.register_source("ref_s0", "./docs/ref_0.md", "Spec v2"),
    )


def _setup_disputed_claims(rv: Reval) -> ScenarioSetup:
    rv.register_source("dsp_s1", "./docs/dsp_1.md", "Session timeout 15m")
    rv.register_source("dsp_s2", "./docs/dsp_2.md", "Session timeout 60m")
    rv.register_source("dsp_s3", "./docs/dsp_3.md", "MFA enforced")

    rv.remember(
        claim_id="dsp_15m",
        subject="dsp_session",
        predicate="timeout",
        object_value="15m",
        statement="Bench dsp session timeout 15m.",
        source_id="dsp_s1",
        authority=AuthorityLevel.AUTHORITATIVE,
    )
    rv.remember(
        claim_id="dsp_mfa",
        subject="dsp_admin",
        predicate="mfa",
        object_value="true",
        statement="Bench dsp admin MFA enabled.",
        source_id="dsp_s3",
    )

    def _drift(eng: Reval) -> None:
        # Conflicting registration marks dsp_15m and dsp_60m both disputed
        eng.remember(
            claim_id="dsp_60m",
            subject="dsp_session",
            predicate="timeout",
            object_value="60m",
            statement="Bench dsp session timeout 60m.",
            source_id="dsp_s2",
        )

    return ScenarioSetup(
        name="disputed_claims",
        description="Incompatible claim introduces bidirectional dispute blocking both under strict policy.",
        all_claim_ids={"dsp_15m", "dsp_60m", "dsp_mfa"},
        ground_truth_affected={"dsp_15m", "dsp_60m"},
        retrieval_query="Bench dsp",
        run_drift=_drift,
    )


def _setup_missing_sources(rv: Reval) -> ScenarioSetup:
    rv.register_source("mis_s0", "./docs/mis_0.md", "Service config v1")
    rv.register_source("mis_s1", "./docs/mis_1.md", "Independent policy v1")
    rv.remember(claim_id="mis_root", subject="mis_root", predicate="p", object_value="1", statement="Bench mis source claim.", source_id="mis_s0")
    rv.remember(
        claim_id="mis_child",
        subject="mis_child",
        predicate="p",
        object_value="1",
        statement="Bench mis derived claim.",
        source_id="mis_s1",
        depends_on=[DependencySpec("mis_root", DependencySemantics.DERIVED_FROM)],
    )
    rv.remember(claim_id="mis_ok", subject="mis_ok", predicate="p", object_value="1", statement="Bench mis independent claim.", source_id="mis_s1")
    return ScenarioSetup(
        name="missing_deleted_sources",
        description="Unavailable/deleted source conservatively marks dependent chain stale without falsifying.",
        all_claim_ids={"mis_root", "mis_child", "mis_ok"},
        ground_truth_affected={"mis_root", "mis_child"},
        retrieval_query="Bench mis",
        run_drift=lambda eng: eng.mark_source_unavailable("mis_s0", reason="Source deleted from disk"),
    )


def _setup_incomplete_coverage(rv: Reval) -> ScenarioSetup:
    rv.register_source("inc_s0", "./docs/inc_0.md", "Token TTL 1h")
    rv.register_source("inc_s1", "./docs/inc_1.md", "Client retry assumption")
    rv.register_source("inc_s2", "./docs/inc_2.md", "Unrelated telemetry rule")
    rv.remember(claim_id="inc_root", subject="inc_root", predicate="p", object_value="1", statement="Bench inc token TTL.", source_id="inc_s0")
    # Real-world dependency on inc_root was omitted by caller/extractor!
    rv.remember(claim_id="inc_unmodeled", subject="inc_unmodeled", predicate="p", object_value="1", statement="Bench inc unmodeled client retry.", source_id="inc_s1")
    rv.remember(claim_id="inc_ctrl", subject="inc_ctrl", predicate="p", object_value="1", statement="Bench inc telemetry.", source_id="inc_s2")
    return ScenarioSetup(
        name="incomplete_dependency_coverage",
        description="Negative control: unmodeled dependency produces an honest false negative.",
        all_claim_ids={"inc_root", "inc_unmodeled", "inc_ctrl"},
        ground_truth_affected={"inc_root", "inc_unmodeled"},
        retrieval_query="Bench inc",
        run_drift=lambda eng: eng.register_source("inc_s0", "./docs/inc_0.md", "Token TTL 5m"),
    )


def _setup_rapid_successive_changes(rv: Reval) -> ScenarioSetup:
    rv.register_source(
        "rap_s0",
        "./docs/rap_0.md",
        "## Auth\nAlgo v1\n\n## Quota\n100/s\n\n## Logging\nJSON\n",
    )
    rv.remember(claim_id="rap_auth", subject="rap_auth", predicate="p", object_value="v1", statement="Bench rap auth v1.", source_id="rap_s0", section_hint="Auth")
    rv.remember(claim_id="rap_quota", subject="rap_quota", predicate="p", object_value="100", statement="Bench rap quota 100.", source_id="rap_s0", section_hint="Quota")
    rv.remember(claim_id="rap_log", subject="rap_log", predicate="p", object_value="json", statement="Bench rap logging JSON.", source_id="rap_s0", section_hint="Logging")

    def _drift(eng: Reval) -> None:
        eng.register_source("rap_s0", "./docs/rap_0.md", "## Auth\nAlgo v2\n\n## Quota\n100/s\n\n## Logging\nJSON\n")
        eng.register_source("rap_s0", "./docs/rap_0.md", "## Auth\nAlgo v3\n\n## Quota\n250/s\n\n## Logging\nJSON\n")

    return ScenarioSetup(
        name="rapid_successive_changes",
        description="Back-to-back source edits isolate cumulative section drift while preserving untouched sections.",
        all_claim_ids={"rap_auth", "rap_quota", "rap_log"},
        ground_truth_affected={"rap_auth", "rap_quota"},
        retrieval_query="Bench rap",
        run_drift=_drift,
    )


def _setup_large_scale(rv: Reval, *, num_sources: int = 50, claims_per_source: int = 5, drifted_sources: int = 6) -> ScenarioSetup:
    all_ids: set[str] = set()
    truly_affected: set[str] = set()

    for s_idx in range(num_sources):
        rv.register_source(
            f"lg_src_{s_idx}",
            f"./docs/lg_{s_idx}.md",
            f"## Spec\nservice_{s_idx} uses protocol v1.\n\n## Notes\nunchanged notes {s_idx}.\n",
        )

    for s_idx in range(num_sources):
        sid = f"lg_src_{s_idx}"
        root_cid = f"lg_{s_idx}_root"
        note_cid = f"lg_{s_idx}_note"
        rv.remember(
            claim_id=root_cid,
            subject=f"lg_service_{s_idx}",
            predicate="protocol",
            object_value="v1",
            statement=f"Bench lg service {s_idx} protocol v1.",
            source_id=sid,
            section_hint="Spec",
        )
        rv.remember(
            claim_id=note_cid,
            subject=f"lg_service_{s_idx}",
            predicate="notes",
            object_value="v1",
            statement=f"Bench lg service {s_idx} notes.",
            source_id=sid,
            section_hint="Notes",
        )
        all_ids.update({root_cid, note_cid})

        prev_cid = root_cid
        for c_idx in range(2, claims_per_source):
            cid = f"lg_{s_idx}_d{c_idx}"
            sem = DependencySemantics.DERIVED_FROM if c_idx % 2 == 0 else DependencySemantics.REFERENCES
            rv.remember(
                claim_id=cid,
                subject=f"lg_service_{s_idx}",
                predicate=f"step_{c_idx}",
                object_value="v1",
                statement=f"Bench lg service {s_idx} detail {c_idx}.",
                source_id=f"lg_src_{(s_idx + 1) % num_sources}",
                section_hint="Notes",
                depends_on=[DependencySpec(prev_cid, sem)],
            )
            all_ids.add(cid)
            if sem == DependencySemantics.DERIVED_FROM:
                prev_cid = cid

        if s_idx < drifted_sources:
            truly_affected.add(root_cid)
            for c_idx in range(2, claims_per_source):
                if c_idx % 2 == 0:
                    truly_affected.add(f"lg_{s_idx}_d{c_idx}")

    def _drift(eng: Reval) -> None:
        for s_idx in range(drifted_sources):
            sid = f"lg_src_{s_idx}"
            eng.register_source(
                sid,
                f"./docs/lg_{s_idx}.md",
                f"## Spec\nservice_{s_idx} uses protocol v2.\n\n## Notes\nunchanged notes {s_idx}.\n",
            )

    return ScenarioSetup(
        name="large_graph_scale",
        description=f"Scale test across {num_sources} sources and {len(all_ids)} claims in a persistent .rl store.",
        all_claim_ids=all_ids,
        ground_truth_affected=truly_affected,
        retrieval_query="Bench lg",
        run_drift=_drift,
    )


def _collect_provenance() -> dict[str, object]:
    git_head = "unknown"
    git_dirty = True
    try:
        git_head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True
        ).strip()
        dirty_out = subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=REPO_ROOT, text=True
        ).strip()
        git_dirty = bool(dirty_out)
    except Exception:
        pass

    hasher = hashlib.sha256()
    source_files = sorted(
        [
            Path(__file__).resolve(),
            *(REPO_ROOT / "packages" / "core" / "src" / "reval").glob("*.py"),
        ]
    )
    for src in source_files:
        if src.is_file():
            hasher.update(src.relative_to(REPO_ROOT).as_posix().encode("utf-8"))
            hasher.update(src.read_bytes())

    try:
        relate_ver = importlib.metadata.version("relate-db")
    except Exception:
        relate_ver = "unknown"

    return {
        "git_head": git_head,
        "working_tree_dirty": git_dirty,
        "evaluated_sources_sha256": hasher.hexdigest(),
        "relate_db_version": relate_ver,
        "python_version": platform.python_version(),
        "os_platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "cpu_count_logical": os.cpu_count(),
        "measured_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def _evaluate_scenario(
    setup_fn: Callable[[Reval], ScenarioSetup],
    *,
    repeats: int,
    persistent_store: bool = False,
) -> dict[str, object]:
    naive_times: list[float] = []
    full_times: list[float] = []
    reval_times: list[float] = []

    scenario_name = ""
    description = ""
    baseline_sig: dict[str, tuple[tuple[str, ...], ...]] | None = None
    all_post_ids: set[str] = set()
    truth: set[str] = set()
    naive_returned: set[str] = set()
    reval_flagged: set[str] = set()
    reval_returned: set[str] = set()

    for idx in range(repeats):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # Strategy 1: Post-drift retrieval without integrity enforcement (ungated baseline).
            # Executes drift into an isolated store prior to timing, then measures only retrieve(ADVISORY)
            # without synthetic claim union additions.
            naive_db: str | Path = (tmp_dir / f"naive_{idx}.rl") if persistent_store else ":memory:"
            with Reval.open(naive_db, workspace_id="contextrotbench-naive") as naive_rv:
                s1 = setup_fn(naive_rv)
                s1.run_drift(naive_rv)
                all_post_naive = {c["id"] for c in naive_rv.list_claims(include_historical=False)}
                t0 = time.perf_counter()
                naive_res = naive_rv.retrieve(s1.retrieval_query, policy=RetrievalPolicy.ADVISORY)
                naive_times.append((time.perf_counter() - t0) * 1000.0)
                cur_naive_returned = {i.claim_id for i in naive_res.items}

            # Strategy 2: Blanket invalidation / full-review baseline.
            # Executes drift prior to timing, then times only list_claims inventory scan modeling flagging all active claims.
            full_db: str | Path = (tmp_dir / f"full_{idx}.rl") if persistent_store else ":memory:"
            with Reval.open(full_db, workspace_id="contextrotbench-full") as full_rv:
                s2 = setup_fn(full_rv)
                s2.run_drift(full_rv)
                t1 = time.perf_counter()
                full_rows = full_rv.list_claims(include_historical=False)
                full_times.append((time.perf_counter() - t1) * 1000.0)
                cur_full_ids = {c["id"] for c in full_rows}

            # Strategy 3: Reval deterministic drift propagation + strict policy gate.
            reval_db: str | Path = (tmp_dir / f"reval_{idx}.rl") if persistent_store else ":memory:"
            with Reval.open(reval_db, workspace_id="contextrotbench") as rv:
                scenario = setup_fn(rv)
                scenario_name = scenario.name
                description = scenario.description
                cur_truth = set(scenario.ground_truth_affected)

                t2 = time.perf_counter()
                scenario.run_drift(rv)
                strict_res = rv.retrieve(scenario.retrieval_query, policy=RetrievalPolicy.STRICT)
                reval_times.append((time.perf_counter() - t2) * 1000.0)

                all_after = {c["id"]: c["status"] for c in rv.list_claims(include_historical=False)}
                cur_reval_ids = set(all_after.keys())
                cur_reval_flagged = {cid for cid, st in all_after.items() if st != "verified"}
                cur_reval_returned = {i.claim_id for i in strict_res.items}

            if all_post_naive != cur_full_ids or cur_full_ids != cur_reval_ids:
                raise RuntimeError(
                    f"Strategy universe mismatch in '{scenario_name}' trial {idx}: "
                    f"naive={len(all_post_naive)}, full={len(cur_full_ids)}, reval={len(cur_reval_ids)}"
                )

            trial_sig = {
                "universe": (tuple(sorted(cur_reval_ids)), tuple(sorted(cur_truth))),
                "naive": (tuple(sorted(cur_naive_returned)),),
                "reval": (tuple(sorted(cur_reval_flagged)), tuple(sorted(cur_reval_returned))),
            }
            if baseline_sig is None:
                baseline_sig = trial_sig
            elif trial_sig != baseline_sig:
                raise RuntimeError(
                    f"Non-deterministic correctness outcome across trials in '{scenario_name}' trial {idx}"
                )

            all_post_ids = cur_reval_ids
            truth = cur_truth
            naive_returned = cur_naive_returned
            reval_flagged = cur_reval_flagged
            reval_returned = cur_reval_returned

    assurance_diag: dict[str, object] | None = None
    if scenario_name == "incomplete_dependency_coverage":
        with Reval.open(":memory:", workspace_id="contextrotbench-assurance") as diag_rv:
            _setup_incomplete_coverage(diag_rv)
            diag_report = diag_rv.assurance()
            assurance_diag = {
                "gaps_by_category": diag_report.gaps_by_category,
                "orphaned_claim_ids": [
                    g.target_id for g in diag_report.gaps if g.category == "orphaned_context"
                ],
                "completeness_warning": diag_report.completeness_warning,
            }

    out: dict[str, object] = {
        "scenario": scenario_name,
        "description": description,
        "storage_mode": "single_file_rl" if persistent_store else "in_memory",
        "per_trial_correctness_consistent": True,
        "strategies": [
            asdict(
                _score_strategy(
                    scenario=scenario_name,
                    strategy="naive_retrieval",
                    repeats=repeats,
                    all_claim_ids=all_post_ids,
                    ground_truth_affected=truth,
                    flagged_ids=set(),
                    returned_ids=naive_returned,
                    latencies_ms=naive_times,
                )
            ),
            asdict(
                _score_strategy(
                    scenario=scenario_name,
                    strategy="full_refresh",
                    repeats=repeats,
                    all_claim_ids=all_post_ids,
                    ground_truth_affected=truth,
                    flagged_ids=all_post_ids,
                    returned_ids=set(),
                    latencies_ms=full_times,
                )
            ),
            asdict(
                _score_strategy(
                    scenario=scenario_name,
                    strategy="reval_selective",
                    repeats=repeats,
                    all_claim_ids=all_post_ids,
                    ground_truth_affected=truth,
                    flagged_ids=reval_flagged,
                    returned_ids=reval_returned,
                    latencies_ms=reval_times,
                )
            ),
        ],
    }
    if assurance_diag is not None:
        out["assurance_diagnostics"] = assurance_diag
    return out


def run_benchmark(
    *,
    repeats: int = 5,
    scale_sources: int = 50,
    scale_claims_per_source: int = 5,
    scale_drifted_sources: int = 6,
) -> dict[str, object]:
    """Execute the full ContextRotBench scenario suite with repeated latency measurements."""
    scenarios: list[tuple[Callable[[Reval], ScenarioSetup], bool]] = [
        (_setup_linear_chains, False),
        (_setup_diamond_dependencies, False),
        (_setup_cyclic_graphs, False),
        (_setup_independent_supports, False),
        (_setup_non_propagating_references, False),
        (_setup_disputed_claims, False),
        (_setup_missing_sources, False),
        (_setup_incomplete_coverage, False),
        (_setup_rapid_successive_changes, False),
        (
            lambda rv: _setup_large_scale(
                rv,
                num_sources=scale_sources,
                claims_per_source=scale_claims_per_source,
                drifted_sources=scale_drifted_sources,
            ),
            True,
        ),
    ]

    suite_results = [
        _evaluate_scenario(fn, repeats=repeats, persistent_store=persist) for fn, persist in scenarios
    ]

    return {
        "benchmark": "ContextRotBench",
        "artifact_version": "0.1.0-corrected",
        "provenance": _collect_provenance(),
        "repeats_per_scenario": repeats,
        "methodology_note": (
            "Measures deterministic local Relate graph invalidation traversal and strict retrieval gating. "
            "Large-scale suite runs against single-file .rl persistence; unit scenarios run against isolated "
            ":memory: Relate stores. Every strategy runs in an isolated post-drift workspace per repeat so "
            "confusion matrices and denominators share the exact post-drift claim universe without synthesizing claim IDs. "
            "Does not include external LLM extraction or network API latency."
        ),
        "timing_boundaries": {
            "naive_retrieval": (
                "Simple post-drift retrieval workload: single rv.retrieve(query, policy=ADVISORY) call in an "
                "isolated drifted workspace without strict integrity blocking. Setup and drift happen prior to timing."
            ),
            "full_refresh": (
                "Blanket invalidation inventory model: single rv.list_claims(include_historical=False) scan "
                "after drift modeling flagging every active claim for unnecessary review. Does not perform full "
                "source re-extraction, verification, or repair execution."
            ),
            "reval_selective": (
                "Full incremental maintenance + strict gate workload: scenario.run_drift(rv) (revision writes, "
                "section diffs, BFS invalidation traversal, decision flagging) PLUS rv.retrieve(query, policy=STRICT). "
                "Setup before drift is excluded."
            ),
            "latency_aggregation": (
                "Median via statistics.median over all N trial durations; p95 via nearest-rank index "
                "sorted(samples)[max(0, ceil(0.95 * N) - 1)]. With N=5 samples, nearest-rank p95 equals "
                "the maximum observed sample and is not a production tail-latency SLA."
            ),
        },
        "metric_definitions": {
            "stale_exposure_rate": "|returned_ids & ground_truth_affected| / max(|returned_ids|, 1)",
            "invalidation_precision": "tp / (tp + fp) [1.0 if tp+fp==0 and fn==0 else 0.0]",
            "invalidation_recall": "tp / (tp + fn) [1.0 if tp+fn==0]",
            "repair_amplification": "fp / max(|truly_unaffected|, 1)",
            "context_availability": "|returned_ids & truly_unaffected| / max(|truly_unaffected|, 1)",
            "preserved_safe": "|returned_ids & truly_unaffected| (unaffected claims actually returned safely)",
        },
        "scenarios": suite_results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run ContextRotBench across graph topologies and scale.")
    parser.add_argument("--repeats", type=int, default=5, help="Repeated trials per scenario. Default: 5")
    parser.add_argument("--scale-sources", type=int, default=50, help="Sources in large_graph_scale. Default: 50")
    args = parser.parse_args(argv)
    report = run_benchmark(repeats=args.repeats, scale_sources=args.scale_sources)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
