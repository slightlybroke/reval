"""Invariants, accounting consistency, and sanity checks for ContextRotBench."""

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
        raw_scen = next(s for s in report["scenarios"] if s["scenario"] == name)
        assert raw_scen["per_trial_correctness_consistent"] is True

        for st in by_strat.values():
            assert st["tp"] + st["fp"] == st["flagged_for_review"]
            assert st["tp"] + st["fn"] == st["ground_truth_affected"]
            assert st["tp"] + st["fp"] + st["fn"] + st["tn"] == st["total_claims"]
            assert st["per_trial_correctness_consistent"] is True
            assert len(st["trial_latencies_ms"]) == 2
            assert all(sample >= 0.0 for sample in st["trial_latencies_ms"])

        naive = by_strat["naive_retrieval"]
        full = by_strat["full_refresh"]
        reval = by_strat["reval_selective"]

        # Same post-drift claim universe across all 3 strategies
        assert naive["total_claims"] == full["total_claims"] == reval["total_claims"]
        assert naive["ground_truth_affected"] == full["ground_truth_affected"] == reval["ground_truth_affected"]

        assert full["context_availability"] == 0.0
        assert naive["stale_exposure_rate"] > 0.0

        if name == "incomplete_dependency_coverage":
            # Negative control must honestly show missing dependency edges yield fn > 0
            assert reval["fn"] > 0
            assert reval["invalidation_recall"] < 1.0
            assert "assurance_diagnostics" in raw_scen
            assert "inc_unmodeled" in raw_scen["assurance_diagnostics"]["orphaned_claim_ids"]
        else:
            assert reval["stale_exposure_rate"] == 0.0
            assert reval["invalidation_precision"] == 1.0
            assert reval["invalidation_recall"] == 1.0
            assert reval["repair_amplification"] == 0.0
            assert reval["context_availability"] == 1.0


def test_contextrotbench_disputed_claims_naive_and_selective_accounting() -> None:
    """Verify disputed_claims post-drift accounting does not synthesize returned IDs."""
    bench = _load_bench()
    report = bench.run_benchmark(repeats=3, scale_sources=10, scale_claims_per_source=5, scale_drifted_sources=2)
    disputed = next(s for s in report["scenarios"] if s["scenario"] == "disputed_claims")
    by_strat = {st["strategy"]: st for st in disputed["strategies"]}

    naive = by_strat["naive_retrieval"]
    full = by_strat["full_refresh"]
    reval = by_strat["reval_selective"]

    # Post-drift disputed universe has 3 claims (dsp_15m, dsp_60m, dsp_mfa), 2 disputed
    assert naive["total_claims"] == 3
    assert naive["ground_truth_affected"] == 2
    assert naive["returned_count"] == 3
    assert naive["stale_exposure_rate"] == round(2 / 3, 4)
    assert naive["preserved_safe"] == 1

    assert full["flagged_for_review"] == 3
    assert full["context_availability"] == 0.0

    assert reval["returned_count"] == 1
    assert reval["flagged_for_review"] == 2
    assert reval["tp"] == 2
    assert reval["fp"] == 0
    assert reval["fn"] == 0
    assert reval["tn"] == 1
    assert reval["stale_exposure_rate"] == 0.0
    assert reval["preserved_safe"] == 1
