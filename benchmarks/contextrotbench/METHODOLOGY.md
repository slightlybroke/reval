# ContextRotBench Methodology & Publication Standard

- **Original release artifact (preserved unchanged):** [`results/v0.1.0.json`](results/v0.1.0.json)  
- **Corrected release-closure artifact (recommended canonical reference):** [`results/v0.1.0-corrected.json`](results/v0.1.0-corrected.json)  
- **Runner source:** [`run_benchmark.py`](run_benchmark.py)

---

## 1. Benchmark Provenance & History

1. **Historical artifact ([`results/v0.1.0.json`](results/v0.1.0.json)):**
   Retained verbatim with its original recorded provenance (`base_git_head: 78cf12d92e1a581b3cae8cc5b4f61793a18097b0`, `working_tree_has_uncommitted_release_changes: true`, `measured_at_utc: 2026-12-07T16:34:50+00:00`, `relate-db==1.5.0`). Note that those pre-commit trials used an earlier `naive_retrieval` construction (`naive_returned | (union_claims - all_ids)`).
2. **Corrected evaluation artifact ([`results/v0.1.0-corrected.json`](results/v0.1.0-corrected.json)):**
   Re-executed cleanly after release-closure accounting fixes:
   - Eliminates synthetic `union_claims - all_ids` claim additions on `naive_retrieval`.
   - Evaluates all three strategies in isolated post-drift workspaces over the **exact same post-drift claim universe**.
   - Asserts deterministic correctness parity (`flagged_ids`, `returned_ids`, `all_ids`, `truth`) across **every repetition `0..repeats-1`** and exports per-trial latency arrays (`trial_latencies_ms`).
   - Records exact provenance at execution time inside `provenance` (`git_head`, `working_tree_dirty`, `evaluated_sources_sha256`, `relate_db_version: 1.5.0`, `python_version: 3.12.10`, `os_platform: Windows-11-10.0.26100-SP0`, `12` logical CPUs, `measured_at_utc: 2026-12-08T21:11:13+00:00`).

---

## 2. Dataset Topologies, Ground Truth & Storage Modes

Every trial builds isolated workspaces (`:memory:` for scenarios 1–9; single-file `.rl` on disk for `large_graph_scale`):

| Scenario | Claims (`GT`) | Storage | Topology & Drift Action | Ground-Truth Affected Set (`truth`) |
| --- | --- | --- | --- | --- |
| `linear_chains` | `16` (`3`) | `:memory:` | 4 sources (`## Core`, `## Ops`), 2-hop `derived_from` -> `requires` chains + section-isolated siblings. `lin_src_0` updates `## Core` only. | `lin_0_c0`, `lin_0_c1`, `lin_0_c2` |
| `diamond_dependencies` | `6` (`4`) | `:memory:` | Convergent DAG + `references` `dia_ref` + control `dia_ctrl`. `dia_s0` drifts. | `dia_root`, `dia_left`, `dia_right`, `dia_join` |
| `cyclic_graphs` | `4` (`3`) | `:memory:` | Mutual cycle `cyc_a <-> cyc_b` + `cyc_down` + `references` `cyc_ref`. `cyc_s0` drifts. | `cyc_a`, `cyc_b`, `cyc_down` |
| `independent_supports` | `5` (`2`) | `:memory:` | Resilient dual-`supports` vs sole-`supports` fragile claim + control. `sup_s_primary` drifts. | `sup_p`, `sup_fragile` |
| `non_propagating_references` | `4` (`2`) | `:memory:` | Citation subgraph isolated via `references` vs `constrained_by`. `ref_s0` drifts. | `ref_root`, `ref_constrained` |
| `disputed_claims` | `3` (`2`) | `:memory:` | Post-drift registration of `dsp_60m` conflicts with `dsp_15m` (`CONTRADICTED_BY`); `dsp_mfa` stays valid. | `dsp_15m`, `dsp_60m` |
| `missing_deleted_sources` | `3` (`2`) | `:memory:` | `mis_root -> derived_from mis_child` + independent `mis_ok`. `mis_s0` marked unavailable. | `mis_root`, `mis_child` |
| `incomplete_dependency_coverage` *(Negative control)* | `3` (`2`) | `:memory:` | `inc_unmodeled` semantically depends on `inc_root` with **omitted `DEPENDS_ON` edge**. Paired with `reval assurance`. | `inc_root`, `inc_unmodeled` |
| `rapid_successive_changes` | `3` (`2`) | `:memory:` | Two sequential edits update `Auth` then `Quota`, preserving `Logging`. | `rap_auth`, `rap_quota` |
| `large_graph_scale` | `250` (`18`) | `.rl` file | `50` sources × `5` claims (`root`, `note`, plus `d2 [derived_from -> root]`, `d3 [references -> d2]`, `d4 [derived_from -> d2]`). First `6` sources drift `## Spec`. | `lg_{0..5}_root`, `lg_{0..5}_d2`, `lg_{0..5}_d4` (`6 × 3 = 18`) |

---

## 3. Baseline Workloads, Timing Boundaries & Metric Denominators

### Workloads & Timing Boundaries
Notice that the three benchmark strategies measure **distinct workloads**—latency numbers compare different operations and must not be read as equivalent rebuild costs:

- **`naive_retrieval` (ungated post-drift retrieval):** Setup and `run_drift` complete before timing so the post-drift claims exist in storage; times only `rv.retrieve(query, policy=ADVISORY)`.
- **`full_refresh` (blanket invalidation inventory model):** Setup and `run_drift` complete before timing; times only `rv.list_claims(include_historical=False)` modeling a blanket flag on every active claim (`flagged = all_claims`, `returned = empty`). It does **not** perform full source re-extraction, LLM verification, or human review.
- **`reval_selective` (incremental integrity maintenance + strict gate):** Times **both** `scenario.run_drift(rv)` (source revision writes, section diffs, Relate BFS invalidation traversal, event logging, decision flagging) **and** `rv.retrieve(query, policy=STRICT)`.

### Exact Metric Definitions & Denominators
Let `all_claims` denote the complete post-drift active claim universe (`total_claims`), `truth = ground_truth_affected`, and `unaffected = all_claims - truth`:

- `tp = |flagged & truth|`, `fp = |flagged - truth|`, `fn = |truth - flagged|`, `tn = |unaffected - flagged|`
- **`stale_exposure_rate`:** `|returned & truth| / max(|returned|, 1)` *(fraction of **returned** claims that belong to `truth`)*
- **`invalidation_precision`:** `tp / (tp + fp)` *(fraction of **flagged** claims genuinely in `truth`; `1.0` when `tp + fp == 0` and `fn == 0`, else `0.0`)*
- **`invalidation_recall`:** `tp / (tp + fn)` *(fraction of **`truth`** claims detected and flagged; `1.0` when `tp + fn == 0`)*
- **`repair_amplification`:** `fp / max(|unaffected|, 1)` *(fraction of **`unaffected`** claims needlessly flagged)*
- **`context_availability`:** `|returned & unaffected| / max(|unaffected|, 1)` *(fraction of **`unaffected`** claims actually returned reliably)*
- **`preserved_safe`:** `|returned & unaffected|` *(raw count of safe unaffected claims returned)*

Note carefully why numerators/denominators differ between retrieval safety (`|returned|`) and invalidation scope (`|flagged|`, `|truth|`, `|unaffected|`): naive retrieval can achieve `1.0` `context_availability` solely because it performs **no blocking** (`stale_exposure_rate > 0`), whereas full refresh drives `stale_exposure_rate` to `0.0` while collapsing `context_availability` to `0.0` and inflating review scope (`repair_amplification = 1.0`). Reval demonstrates **92.8% review-scope reduction** (`18` flagged vs `250`) and preservation of unaffected knowledge, not lower immediate microbenchmark latency than an unfiltered scan.

### Latency Summary Rules (`N = 5` Repeats)
- **Median:** `statistics.median` over all `5` trial millisecond samples.
- **P95:** Nearest-rank index `sorted(samples)[max(0, math.ceil(0.95 * 5) - 1)]` -> equals the **maximum (`sorted[4]`)** of `5` samples. This is an observed sample maximum across `5` local trials, **not** a production tail-latency SLA.
- **Controlled instrumentation separation:** Separate `cProfile` statement instrumentation on `large_graph_scale` in v0.1.0 measured a drop from `199.03 ms` (`171` statements) to `145.46 ms` (`127` statements); instrumented profiles must **not** be compared directly against un-instrumented `ContextRotBench` wall-clock timings (`140.25 ms` median earlier vs `217.76 ms` median in `v0.1.0-corrected.json` due to isolated store construction per strategy and host load).

---

## 4. Measured Results Summary (`v0.1.0-corrected.json`, `N = 5`)

Per-trial correctness signatures (`all_claims`, `truth`, `flagged`, `returned`) matched identically across all `5` repetitions for every scenario and strategy:

| Scenario (`claims`, `gt`) | Strategy | Confusion `(tp/fp/fn/tn)` | Returned (`safe`) | Stale Exp. | Prec / Rec | Amp / Avail | Median / Max (`p95`) ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `linear_chains` (`16`, `3`) | `naive_retrieval` | `0/0/3/13` | `16` (`13`) | `0.1875` | `0.0000 / 0.0000` | `0.0000 / 1.0000` | `1.89 / 3.72` |
| `linear_chains` (`16`, `3`) | `full_refresh` | `3/13/0/0` | `0` (`0`) | `0.0000` | `0.1875 / 1.0000` | `1.0000 / 0.0000` | `1.20 / 2.40` |
| `linear_chains` (`16`, `3`) | `reval_selective` | `3/0/0/13` | `13` (`13`) | `0.0000` | `1.0000 / 1.0000` | `0.0000 / 1.0000` | `13.68 / 41.88` |
| `diamond_dependencies` (`6`, `4`) | `reval_selective` | `4/0/0/2` | `2` (`2`) | `0.0000` | `1.0000 / 1.0000` | `0.0000 / 1.0000` | `25.58 / 29.77` |
| `cyclic_graphs` (`4`, `3`) | `reval_selective` | `3/0/0/1` | `1` (`1`) | `0.0000` | `1.0000 / 1.0000` | `0.0000 / 1.0000` | `18.97 / 22.77` |
| `independent_supports` (`5`, `2`) | `reval_selective` | `2/0/0/3` | `3` (`3`) | `0.0000` | `1.0000 / 1.0000` | `0.0000 / 1.0000` | `21.05 / 22.38` |
| `non_propagating_references` (`4`, `2`) | `reval_selective` | `2/0/0/2` | `2` (`2`) | `0.0000` | `1.0000 / 1.0000` | `0.0000 / 1.0000` | `14.38 / 15.02` |
| `disputed_claims` (`3`, `2`) | `naive_retrieval` | `0/0/2/1` | `3` (`1`) | `0.6667` | `0.0000 / 0.0000` | `0.0000 / 1.0000` | `1.43 / 1.56` |
| `disputed_claims` (`3`, `2`) | `reval_selective` | `2/0/0/1` | `1` (`1`) | `0.0000` | `1.0000 / 1.0000` | `0.0000 / 1.0000` | `11.46 / 13.26` |
| `missing_deleted_sources` (`3`, `2`) | `reval_selective` | `2/0/0/1` | `1` (`1`) | `0.0000` | `1.0000 / 1.0000` | `0.0000 / 1.0000` | `12.71 / 15.08` |
| `incomplete_dependency_coverage` *(Neg. ctrl)* (`3`, `2`) | `reval_selective` | `1/0/1/1` | `2` (`1`) | `0.5000` | `1.0000 / 0.5000` | `0.0000 / 1.0000` | `12.21 / 13.30` |
| `rapid_successive_changes` (`3`, `2`) | `reval_selective` | `2/0/0/1` | `1` (`1`) | `0.0000` | `1.0000 / 1.0000` | `0.0000 / 1.0000` | `24.13 / 27.88` |
| `large_graph_scale` (`250`, `18`, `.rl`) | `naive_retrieval` | `0/0/18/232` | `250` (`232`) | `0.0720` | `0.0000 / 0.0000` | `0.0000 / 1.0000` | `28.62 / 29.17` |
| `large_graph_scale` (`250`, `18`, `.rl`) | `full_refresh` | `18/232/0/0` | `0` (`0`) | `0.0000` | `0.0720 / 1.0000` | `1.0000 / 0.0000` | `21.80 / 24.65` |
| `large_graph_scale` (`250`, `18`, `.rl`) | `reval_selective` | `18/0/0/232` | `232` (`232`) | `0.0000` | `1.0000 / 1.0000` | `0.0000 / 1.0000` | `217.76 / 222.77` |

*(See [`results/v0.1.0-corrected.json`](results/v0.1.0-corrected.json) for all remaining strategy rows and raw `trial_latencies_ms` arrays across every repeat.)*

---

## 5. Negative Control & Scope Limitations

- **Negative-control limit (`incomplete_dependency_coverage`):** When a real-world relationship (`inc_unmodeled`) is never recorded as a `DEPENDS_ON` edge, Reval produces `tp=1, fn=1` (`0.5000` recall, `0.5000` stale exposure). Running `rv.assurance()` flags `inc_unmodeled` under `orphaned_context`; however, structural Assurance checks identify observable graph gaps rather than guaranteeing discovery of hidden external domain coupling.
- **Controlled synthetic scope:** `ContextRotBench` evaluates deterministic local graph rules over registered relationships and does **not** include external LLM latency or unstructured document comprehension accuracy (documented separately in [`examples/repo-dogfooding/AGENT_EVAL_REPORT.md`](../../examples/repo-dogfooding/AGENT_EVAL_REPORT.md)).
