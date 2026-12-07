# ContextRotBench Methodology & Publication Standard (v0.1.0)

Machine-readable benchmark artifact: [`results/v0.1.0.json`](results/v0.1.0.json)  
Runner source: [`run_benchmark.py`](run_benchmark.py)

## 1. Benchmark Provenance & Environment

Exact provenance fields captured at measurement time inside [`results/v0.1.0.json`](results/v0.1.0.json):

| Field | Recorded Value |
| --- | --- |
| Release version | `0.1.0` (feature freeze) |
| Base git `HEAD` | `78cf12d92e1a581b3cae8cc5b4f61793a18097b0` *(working tree contains uncommitted v0.1.0 release files pending commit/tag)* |
| `relate-db` version | `1.5.0` |
| Python version | `3.12.10` |
| OS / Platform | `Windows-11-10.0.26100-SP0` |
| Architecture / CPU | `AMD64`, `Intel64 Family 6 Model 154 Stepping 4, GenuineIntel` (`12` logical CPUs) |
| Trials per scenario | `repeats = 5` |
| Measured timestamp | `2026-12-07T16:34:50.806962+00:00` |

## 2. Dataset Topologies, Ground Truth & Persistence Modes

Every trial creates a fresh isolated store (`:memory:` for unit topology scenarios 1–9; single-file `.rl` on disk for `large_graph_scale`), initializes the source/claim/dependency graph, and runs three strategies:

| Scenario | Claims (`GT`) | Store | Dependency Topology & Drift Action | Ground-Truth Affected Set (`truth`) |
| --- | --- | --- | --- | --- |
| `linear_chains` | `16` (`3`) | `:memory:` | 4 sources (`## Core`, `## Ops`), 2-hop `derived_from` -> `requires` chains (`c0 -> c1 -> c2`) + section-isolated `ops` sibling. `lin_src_0` updates `## Core` only. | `lin_0_c0`, `lin_0_c1`, `lin_0_c2` |
| `diamond_dependencies` | `6` (`4`) | `:memory:` | Convergent DAG (`root` -> `derived_from` `left` & `constrained_by` `right` -> `requires` `join`), plus `references` `ref` and unrelated `ctrl`. `dia_s0` drifts. | `dia_root`, `dia_left`, `dia_right`, `dia_join` |
| `cyclic_graphs` | `4` (`3`) | `:memory:` | Mutual cycle `cyc_a <-> cyc_b` (`requires`) + `derived_from` `cyc_down` + `references` `cyc_ref`. `cyc_s0` drifts. | `cyc_a`, `cyc_b`, `cyc_down` |
| `independent_supports` | `5` (`2`) | `:memory:` | `sup_resilient` (`supports` primary + backup) vs `sup_fragile` (`supports` primary only) + `sup_ctrl`. `sup_s_primary` drifts. | `sup_p`, `sup_fragile` |
| `non_propagating_references` | `4` (`2`) | `:memory:` | `ref_cite_only` (`references -> ref_root`) -> `ref_after_ref` (`derived_from`), plus direct `constrained_by` `ref_constrained`. `ref_s0` drifts. | `ref_root`, `ref_constrained` |
| `disputed_claims` | `3` (`2`) | `:memory:` | Conflicting assertion (`dsp_60m`) registered for same subject+predicate+environment triggers `CONTRADICTED_BY` with `dsp_15m`. | `dsp_15m`, `dsp_60m` |
| `missing_deleted_sources` | `3` (`2`) | `:memory:` | `mis_root -> derived_from mis_child` + independent `mis_ok`. `mark_source_unavailable("mis_s0")` runs. | `mis_root`, `mis_child` |
| `incomplete_dependency_coverage` *(Negative control)* | `3` (`2`) | `:memory:` | `inc_unmodeled` depends semantically on `inc_root`, **omitting the explicit `DEPENDS_ON` edge**. `inc_s0` drifts. Paired with `reval assurance`. | `inc_root`, `inc_unmodeled` |
| `rapid_successive_changes` | `3` (`2`) | `:memory:` | 3 sectioned claims (`Auth`, `Quota`, `Logging`); two immediate sequential edits alter `Auth` then `Quota`, sparing `Logging`. | `rap_auth`, `rap_quota` |
| `large_graph_scale` | `250` (`18`) | `.rl` file | `50` sources × `5` claims (`root`, `note`, plus 3 dependents alternating `derived_from` and `references`). First `6` sources alter `## Spec` (`6 × 3 = 18` affected). | `lg_{0..5}_root` and `lg_{0..5}_d2` |

## 3. Metric & Latency Definitions

For each trial over claim universe `all_claim_ids`, unaffected set `truly_unaffected = all_claim_ids - ground_truth_affected`:

- **Confusion counts:**
  - `tp = |flagged & ground_truth_affected|`
  - `fp = |flagged - ground_truth_affected|`
  - `fn = |ground_truth_affected - flagged|`
  - `tn = |truly_unaffected - flagged|`
- **`stale_exposure_rate`:** `|returned & ground_truth_affected| / max(|returned|, 1)`
- **`invalidation_precision`:** `tp / (tp + fp)` (defined as `1.0` when `tp + fp == 0` and `fn == 0`, else `0.0`)
- **`invalidation_recall`:** `tp / (tp + fn)` (defined as `1.0` when `tp + fn == 0`)
- **`repair_amplification`:** `fp / max(|truly_unaffected|, 1)`
- **`context_availability`:** `|returned & truly_unaffected| / max(|truly_unaffected|, 1)`
- **Median & P95 latency:** Over `N = 5` trial durations in milliseconds, median is `statistics.median(samples)` and P95 is nearest-rank `sorted(samples)[max(0, math.ceil(0.95 * len(samples)) - 1)]` (with `N = 5`, nearest-rank P95 selects index `4`, i.e., the slowest of 5 trials).

### Timing Boundaries

- **`naive_retrieval`:** Single `rv.retrieve(query, policy=ADVISORY)` call before drift handling.
- **`full_refresh`:** Single `rv.list_claims(include_historical=False)` scan modeling a blanket rebuild flagging every active claim.
- **`reval_selective`:** Wraps **both** `scenario.run_drift(rv)` (source revision persistence, content/section diffing, Relate BFS invalidation traversal, event logging, decision/repair task updates) **and** `rv.retrieve(query, policy=STRICT)`. Graph setup before drift is excluded. External LLM network latency is excluded.

## 4. Measured Results Summary (`N = 5` Repeats)

Exact counts reproduced from [`results/v0.1.0.json`](results/v0.1.0.json):

| Scenario (`claims`, `gt`) | Strategy | Confusion `(tp/fp/fn/tn)` | Stale Exp. | Prec / Rec | Repair Amp. | Context Avail. | Median / P95 (ms) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `linear_chains` (`16`, `3`) | `naive_retrieval` | `0 / 0 / 3 / 13` | `0.1875` | `0.0000 / 0.0000` | `0.0000` | `1.0000` | `2.29 / 3.23` |
| `linear_chains` (`16`, `3`) | `full_refresh` | `3 / 13 / 0 / 0` | `0.0000` | `0.1875 / 1.0000` | `1.0000` | `0.0000` | `1.89 / 2.70` |
| `linear_chains` (`16`, `3`) | `reval_selective` | `3 / 0 / 0 / 13` | `0.0000` | `1.0000 / 1.0000` | `0.0000` | `1.0000` | `21.61 / 24.93` |
| `diamond_dependencies` (`6`, `4`) | `reval_selective` | `4 / 0 / 0 / 2` | `0.0000` | `1.0000 / 1.0000` | `0.0000` | `1.0000` | `26.33 / 28.16` |
| `cyclic_graphs` (`4`, `3`) | `reval_selective` | `3 / 0 / 0 / 1` | `0.0000` | `1.0000 / 1.0000` | `0.0000` | `1.0000` | `24.28 / 35.36` |
| `independent_supports` (`5`, `2`) | `reval_selective` | `2 / 0 / 0 / 3` | `0.0000` | `1.0000 / 1.0000` | `0.0000` | `1.0000` | `33.77 / 42.33` |
| `non_propagating_references` (`4`, `2`) | `reval_selective` | `2 / 0 / 0 / 2` | `0.0000` | `1.0000 / 1.0000` | `0.0000` | `1.0000` | `14.35 / 17.73` |
| `disputed_claims` (`3`, `2`) | `reval_selective` | `2 / 0 / 0 / 1` | `0.0000` | `1.0000 / 1.0000` | `0.0000` | `1.0000` | `9.56 / 10.42` |
| `missing_deleted_sources` (`3`, `2`) | `reval_selective` | `2 / 0 / 0 / 1` | `0.0000` | `1.0000 / 1.0000` | `0.0000` | `1.0000` | `14.05 / 16.16` |
| `incomplete_dependency_coverage` (`3`, `2`) | `reval_selective` | `1 / 0 / 1 / 1` | `0.5000` | `1.0000 / 0.5000` | `0.0000` | `1.0000` | `15.21 / 16.95` |
| `rapid_successive_changes` (`3`, `2`) | `reval_selective` | `2 / 0 / 0 / 1` | `0.0000` | `1.0000 / 1.0000` | `0.0000` | `1.0000` | `25.03 / 28.30` |
| `large_graph_scale` (`250`, `18`, `.rl`) | `naive_retrieval` | `0 / 0 / 18 / 232` | `0.0720` | `0.0000 / 0.0000` | `0.0000` | `1.0000` | `16.37 / 22.34` |
| `large_graph_scale` (`250`, `18`, `.rl`) | `full_refresh` | `18 / 232 / 0 / 0` | `0.0000` | `0.0720 / 1.0000` | `1.0000` | `0.0000` | `12.28 / 17.10` |
| `large_graph_scale` (`250`, `18`, `.rl`) | `reval_selective` | `18 / 0 / 0 / 232` | `0.0000` | `1.0000 / 1.0000` | `0.0000` | `1.0000` | `140.25 / 164.89` |

## 5. Negative Control & Controlled Instrumentation Separation

- **Negative-control behavior (`incomplete_dependency_coverage`):** When a real-world dependency edge is absent (`inc_unmodeled`), Reval produces `tp=1, fn=1`, yielding `invalidation_recall = 0.5000` and `stale_exposure_rate = 0.5000`. Running `rv.assurance()` against that same topology surfaces `orphaned_context` gaps on `inc_unmodeled` (`assurance_diagnostics` inside `results/v0.1.0.json`).
- **Controlled instrumentation vs cross-run timings:** Dedicated single-run `cProfile` + statement-counting instrumentation on `large_graph_scale` measured an in-process Cypher reduction from `199.03 ms` (`171` statements) to `145.46 ms` (`127` statements) from adding static Relate node labels and batched `VERIFIED_AGAINST` updates. Those instrumented statement profiles are **not directly comparable** to un-instrumented 5-repeat wall-clock runs (`85.22 ms` median earlier vs `140.25 ms` median under heavier host load at freeze capture) because host thermal/OS disk I/O conditions vary across runs.

## 6. Known Limitations

- Synthesized scenarios test explicit deterministic rules and registered graph dependencies; they do **not** claim universal accuracy, universal zero stale exposure in under-modeled real repositories, or bounded latency on arbitrary external LLM APIs or multi-million-node graphs.
- Real-world assistant performance additionally reflects external model API turnaround and rate-limit behavior, documented separately in [`examples/repo-dogfooding/AGENT_EVAL_REPORT.md`](../../examples/repo-dogfooding/AGENT_EVAL_REPORT.md).
