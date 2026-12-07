"""Invariants and sanity checks for ContextRotBench scenarios and scoring."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[2]
BENCH_PATH = REPO_ROOT / "benchmarks" / "contextrotbench" / "run_benchmark.py"


def _load_bench() -> ModuleType:
    spec = importlib.util.spec_from_file_location("contextrotbench_mod", BENCH_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["contextrotbench_mod"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_contextrotbench_all_scenarios_and_metric_invariants() -> None:
    bench = _load_bench()
    report = bench.run_benchmark(repeats=2, scale_sources=20, scale_claims_per_source=5, scale_drifted_sources=3)
    scenarios = {s["scenario"]: {st["strategy"]: st for st in s["strategies"]} for s in report["scenarios"]}

    expected = {
        "linear_chains",
        "diamond_dependencies",
        "cyclic_graphs",
        "independent_supports",
        "non_propagating_references",
        "disputed_claims",
        "missing_deleted_sources",
        "incomplete_dependency_coverage",
        "rapid_successive_changes",
        "large_graph_scale",
    }
    assert set(scenarios.keys()) == expected

    for name, by_strat in scenarios.items():
        for st in by_strat.values():
            assert st["tp"] + st["fp"] == st["flagged_for_review"]
            assert st["tp"] + st["fn"] == st["ground_truth_affected"]
            assert st["tp"] + st["fp"] + st["fn"] + st["tn"] == st["total_claims"]

        naive = by_strat["naive_retrieval"]
        full = by_strat["full_refresh"]
        reval = by_strat["reval_selective"]

        assert full["context_availability"] == 0.0
        assert naive["stale_exposure_rate"] > 0.0

        if name == "incomplete_dependency_coverage":
            # Negative control must honestly show missing dependency edges yield fn > 0
            assert reval["fn"] > 0
            assert reval["invalidation_recall"] < 1.0
            raw_scen = next(s for s in report["scenarios"] if s["scenario"] == name)
            assert "assurance_diagnostics" in raw_scen
            assert "inc_unmodeled" in raw_scen["assurance_diagnostics"]["orphaned_claim_ids"]
        else:
            assert reval["stale_exposure_rate"] == 0.0
            assert reval["invalidation_precision"] == 1.0
            assert reval["invalidation_recall"] == 1.0
            assert reval["repair_amplification"] == 0.0
            assert reval["context_availability"] == 1.0
