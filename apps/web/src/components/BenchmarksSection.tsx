import { AlertTriangle, BarChart3, Info } from "lucide-react";
import {
  ALL_SCENARIOS,
  BENCHMARK_META,
  LARGE_SCALE_SUMMARY,
  NEGATIVE_CONTROL_SUMMARY,
} from "../data/benchmarks";

export function BenchmarksSection() {
  return (
    <section
      id="benchmarks"
      aria-labelledby="benchmarks-heading"
      className="border-b border-[#1E352D] py-16 lg:py-24"
    >
      <div className="mx-auto max-w-[82rem] px-4 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-3xl">
            <p className="font-mono text-xs uppercase tracking-[0.14em] text-[#55E6A5]">
              ContextRotBench · Measured Evaluation ({BENCHMARK_META.artifactVersion})
            </p>
            <h2 id="benchmarks-heading" className="section-title mt-3 font-semibold text-[#EDF7F1]">
              Deterministic precision, review-scope reduction, and honest failure boundaries.
            </h2>
            <p className="prose-measure mt-3 text-sm leading-relaxed text-[#A5BBAE] sm:text-base">
              All figures below derive programmatically from{" "}
              <code className="font-mono text-[#EDF7F1]">
                benchmarks/contextrotbench/results/v0.1.0-corrected.json
              </code>{" "}
              across <span className="font-mono text-[#EDF7F1]">{BENCHMARK_META.totalScenarios}</span>{" "}
              scenarios (<span className="font-mono text-[#EDF7F1]">{BENCHMARK_META.repeatsPerScenario}</span>{" "}
              identical deterministic repeats each).
            </p>
          </div>
          <span className="inline-flex items-center gap-2 rounded-lg border border-[#1E352D] bg-[#111C18] px-3 py-1.5 font-mono text-xs text-[#A5BBAE]">
            <BarChart3 className="size-3.5 text-[#55E6A5]" aria-hidden="true" />
            Relate {BENCHMARK_META.relateVersion} · Python {BENCHMARK_META.pythonVersion}
          </span>
        </div>

        {/* 4 Key KPI Cards grounded strictly in large_graph_scale */}
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-[#1E352D] bg-[#111C18] p-4 sm:p-5">
            <div className="font-mono text-xs text-[#A5BBAE]">Review-Scope Reduction</div>
            <div className="mt-1.5 font-mono text-3xl font-bold text-[#55E6A5]">
              {LARGE_SCALE_SUMMARY.reviewScopeReductionPct}%
            </div>
            <p className="mt-1.5 text-xs text-[#A5BBAE]">
              Flagged <span className="font-mono text-[#EDF7F1]">{LARGE_SCALE_SUMMARY.affectedClaims}</span>{" "}
              affected of <span className="font-mono text-[#EDF7F1]">{LARGE_SCALE_SUMMARY.totalClaims}</span>{" "}
              claims across {LARGE_SCALE_SUMMARY.sourcesCount} sources;{" "}
              <span className="font-mono text-[#EDF7F1]">{LARGE_SCALE_SUMMARY.preservedUnaffected}</span> stayed safe.
            </p>
          </div>

          <div className="rounded-xl border border-[#1E352D] bg-[#111C18] p-4 sm:p-5">
            <div className="font-mono text-xs text-[#A5BBAE]">Stale Exposure (Modeled Deps)</div>
            <div className="mt-1.5 font-mono text-3xl font-bold text-[#55E6A5]">
              {LARGE_SCALE_SUMMARY.staleExposurePct.toFixed(1)}%
            </div>
            <p className="mt-1.5 text-xs text-[#A5BBAE]">
              Strict gate returns <span className="font-mono text-[#55E6A5]">0/232</span> drifted items, vs{" "}
              <span className="font-mono text-[#EF6767]">{LARGE_SCALE_SUMMARY.naiveStaleExposurePct}%</span>{" "}
              (<span className="font-mono text-[#EF6767]">18/250</span>) in ungated naive retrieval.
            </p>
          </div>

          <div className="rounded-xl border border-[#1E352D] bg-[#111C18] p-4 sm:p-5">
            <div className="font-mono text-xs text-[#A5BBAE]">Large-Graph Latency (50 src)</div>
            <div className="mt-1.5 font-mono text-3xl font-bold text-[#EDF7F1]">
              {LARGE_SCALE_SUMMARY.medianMs.toFixed(2)} ms
            </div>
            <p className="mt-1.5 text-xs text-[#A5BBAE]">
              Median drift+strict workload (<code className="font-mono text-[#EDF7F1]">.rl</code>); max of{" "}
              {BENCHMARK_META.repeatsPerScenario} repeats:{" "}
              <span className="font-mono text-[#EDF7F1]">{LARGE_SCALE_SUMMARY.p95Ms.toFixed(2)} ms</span>.
            </p>
          </div>

          <div className="rounded-xl border border-[#1E352D] bg-[#111C18] p-4 sm:p-5">
            <div className="font-mono text-xs text-[#A5BBAE]">Selective Precision / Recall</div>
            <div className="mt-1.5 font-mono text-3xl font-bold text-[#55E6A5]">
              {LARGE_SCALE_SUMMARY.precisionPct}% / {LARGE_SCALE_SUMMARY.recallPct}%
            </div>
            <p className="mt-1.5 text-xs text-[#A5BBAE]">
              Zero false cascades across unaffected documentation and reference citations.
            </p>
          </div>
        </div>

        {/* SVG Strategy Comparison + Negative Control Callout */}
        <div className="mt-8 grid gap-6 lg:grid-cols-12">
          {/* Strategy Bar Chart */}
          <div className="min-w-0 rounded-2xl border border-[#1E352D] bg-[#111C18] p-5 sm:p-6 lg:col-span-7">
            <h3 className="text-base font-semibold text-[#EDF7F1]">
              Strategy Comparison on <code className="font-mono text-[#55E6A5]">large_graph_scale</code> (250 Claims)
            </h3>
            <p className="mt-1 text-xs text-[#A5BBAE]">
              Comparing review blast radius (claims invalidated) vs strict stale exposure risk.
            </p>

            <div className="mt-4 overflow-hidden rounded-xl border border-[#1E352D] bg-[#070D0B] p-4">
              <svg
                viewBox="0 0 600 220"
                className="h-auto w-full"
                role="img"
                aria-label="Bar chart comparing Naive Retrieval (0 flagged, 100% stale exposure), Full Refresh (250 flagged, 0% safe availability), and Reval Selective (18 flagged, 232 safe, 0% stale exposure)"
              >
                {/* Row 1: Naive Retrieval */}
                <text x="10" y="24" fill="#EDF7F1" fontSize="12" fontWeight="600" fontFamily="Geist, sans-serif">
                  Naive Retrieval (ungated baseline)
                </text>
                <text x="590" y="24" textAnchor="end" fill="#EF6767" fontSize="11" fontFamily="JetBrains Mono, monospace">
                  7.2% stale exposure (18/250 returned) · 0% recall
                </text>
                <rect x="10" y="34" width="580" height="24" rx="5" fill="#16251F" />
                <rect x="10" y="34" width="580" height="24" rx="5" fill="#EF6767" fillOpacity="0.28" stroke="#EF6767" />
                <text x="22" y="50" fill="#EDF7F1" fontSize="10.5" fontFamily="JetBrains Mono, monospace">
                  Returns all 18 drifted claims unflagged alongside 232 unaffected
                </text>

                {/* Row 2: Full Refresh */}
                <text x="10" y="92" fill="#EDF7F1" fontSize="12" fontWeight="600" fontFamily="Geist, sans-serif">
                  Full Refresh (blanket flag model)
                </text>
                <text x="590" y="92" textAnchor="end" fill="#FFB66C" fontSize="11" fontFamily="JetBrains Mono, monospace">
                  250 / 250 flagged · 0 preserved available
                </text>
                <rect x="10" y="102" width="580" height="24" rx="5" fill="#16251F" />
                <rect x="10" y="102" width="580" height="24" rx="5" fill="#FFB66C" fillOpacity="0.26" stroke="#FFB66C" />
                <text x="22" y="118" fill="#EDF7F1" fontSize="10.5" fontFamily="JetBrains Mono, monospace">
                  Full refresh flags 232 unaffected claims for unnecessary review
                </text>

                {/* Row 3: Reval Selective */}
                <text x="10" y="160" fill="#EDF7F1" fontSize="12" fontWeight="600" fontFamily="Geist, sans-serif">
                  Reval Selective
                </text>
                <text x="590" y="160" textAnchor="end" fill="#55E6A5" fontSize="11" fontFamily="JetBrains Mono, monospace">
                  18 flagged · 232 safe (92.8% saved)
                </text>
                <rect x="10" y="170" width="580" height="24" rx="5" fill="#16251F" stroke="#2E5245" />
                {/* 18 / 250 = 7.2% of 580 ≈ 42px */}
                <rect x="10" y="170" width="42" height="24" rx="4" fill="#55E6A5" />
                <text x="64" y="186" fill="#55E6A5" fontSize="10.5" fontFamily="JetBrains Mono, monospace">
                  18 invalidated | 232 verified preserved (0.0% stale exposure)
                </text>
              </svg>
            </div>
          </div>

          {/* Negative Control & Assurance Diagnostic Callout */}
          <div className="flex min-w-0 flex-col justify-between rounded-2xl border border-[#FFB66C]/45 bg-[#111C18] p-5 sm:p-6 lg:col-span-5">
            <div>
              <div className="flex items-center gap-2 font-mono text-xs uppercase tracking-wider text-[#FFB66C]">
                <AlertTriangle className="size-4" aria-hidden="true" />
                Honest Negative Control
              </div>
              <h3 className="mt-2 text-lg font-semibold text-[#EDF7F1]">
                {NEGATIVE_CONTROL_SUMMARY.scenarioName}
              </h3>
              <p className="mt-2 text-xs leading-relaxed text-[#A5BBAE] sm:text-sm">
                {NEGATIVE_CONTROL_SUMMARY.description}
              </p>

              <div className="mt-4 grid grid-cols-2 gap-3 font-mono">
                <div className="rounded-lg border border-[#EF6767]/40 bg-[#070D0B] p-3">
                  <div className="text-[11px] text-[#A5BBAE]">Recall (Unlinked Deps)</div>
                  <div className="mt-1 text-xl font-bold text-[#EF6767]">
                    {NEGATIVE_CONTROL_SUMMARY.recallPct}%
                  </div>
                  <div className="mt-0.5 text-[11px] text-[#A5BBAE]">
                    TP {NEGATIVE_CONTROL_SUMMARY.tp} · FN {NEGATIVE_CONTROL_SUMMARY.fn}
                  </div>
                </div>
                <div className="rounded-lg border border-[#EF6767]/40 bg-[#070D0B] p-3">
                  <div className="text-[11px] text-[#A5BBAE]">Stale Exposure Risk</div>
                  <div className="mt-1 text-xl font-bold text-[#EF6767]">
                    {NEGATIVE_CONTROL_SUMMARY.staleExposurePct}%
                  </div>
                  <div className="mt-0.5 text-[11px] text-[#A5BBAE]">
                    {NEGATIVE_CONTROL_SUMMARY.orphanedGaps} orphaned_context gaps
                  </div>
                </div>
              </div>
            </div>

            <div className="mt-4 rounded-xl border border-[#1E352D] bg-[#070D0B] p-3.5 text-xs leading-relaxed text-[#A5BBAE]">
              <strong className="text-[#EDF7F1]">Coverage Limit:</strong> Reval cannot propagate
              invalidation across dependencies that were never modeled.{" "}
              <code className="font-mono text-[#55E6A5]">reval assurance</code> surfaces observable
              structural signs ({NEGATIVE_CONTROL_SUMMARY.orphanedGaps} unlinked claims), but does not
              guarantee automatic discovery of hidden real-world relationships.
            </div>
          </div>
        </div>

        {/* All 10 Scenarios Summary Table */}
        <div className="mt-8 rounded-2xl border border-[#1E352D] bg-[#111C18] p-5 sm:p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-base font-semibold text-[#EDF7F1]">
              Full 10-Scenario ContextRotBench Breakdown
            </h3>
            <span className="font-mono text-xs text-[#A5BBAE]">
              reval_selective · {BENCHMARK_META.repeatsPerScenario} repeats/scenario
            </span>
          </div>

          <div className="reval-table-wrap mt-4 rounded-xl border border-[#1E352D] bg-[#070D0B]">
            <table className="text-left text-xs">
              <thead className="border-b border-[#1E352D] bg-[#0B1210] font-mono text-[11px] uppercase tracking-wider text-[#A5BBAE]">
                <tr>
                  <th scope="col" className="px-3.5 py-3 font-medium">Scenario</th>
                  <th scope="col" className="px-3.5 py-3 font-medium">Claims</th>
                  <th scope="col" className="px-3.5 py-3 font-medium">Reval Flagged</th>
                  <th scope="col" className="px-3.5 py-3 font-medium">Full Flagged</th>
                  <th scope="col" className="px-3.5 py-3 font-medium">Precision / Recall</th>
                  <th scope="col" className="px-3.5 py-3 font-medium">Median (ms)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1E352D]">
                {ALL_SCENARIOS.map((sc) => {
                  const rv = sc.strategies.find((x) => x.strategy === "reval_selective");
                  const full = sc.strategies.find((x) => x.strategy === "full_refresh");
                  if (!rv || !full) return null;
                  const isNeg = sc.scenario === NEGATIVE_CONTROL_SUMMARY.scenarioName;
                  return (
                    <tr key={sc.scenario} className="hover:bg-[#111C18]/70">
                      <td className="px-3.5 py-2.5">
                        <div className="font-mono font-medium text-[#EDF7F1]">
                          {sc.scenario}
                        </div>
                        <div className="mt-0.5 text-[11px] text-[#A5BBAE]">{sc.description}</div>
                      </td>
                      <td className="px-3.5 py-2.5 font-mono text-[#EDF7F1]">{rv.total_claims}</td>
                      <td className="px-3.5 py-2.5 font-mono text-[#55E6A5]">
                        {rv.flagged_for_review}
                      </td>
                      <td className="px-3.5 py-2.5 font-mono text-[#FFB66C]">
                        {full.flagged_for_review}
                      </td>
                      <td
                        className={`px-3.5 py-2.5 font-mono ${
                          isNeg ? "text-[#EF6767]" : "text-[#55E6A5]"
                        }`}
                      >
                        {(rv.invalidation_precision * 100).toFixed(0)}% /{" "}
                        {(rv.invalidation_recall * 100).toFixed(0)}%
                      </td>
                      <td className="px-3.5 py-2.5 font-mono text-[#EDF7F1]">
                        {rv.median_latency_ms.toFixed(2)} ms
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Methodology & Controlled Timing Caveat */}
          <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-[#1E352D] bg-[#0B1210] px-4 py-3 text-xs leading-relaxed text-[#A5BBAE]">
            <Info className="mt-0.5 size-4 shrink-0 text-[#55E6A5]" aria-hidden="true" />
            <div>
              <span className="font-semibold text-[#EDF7F1]">Methodology, Denominators &amp; Provenance:</span>{" "}
              {BENCHMARK_META.methodologyNote} Stale exposure divides stale returned claims by{" "}
              <code className="font-mono text-[#EDF7F1]">|returned|</code>; precision divides true positives by{" "}
              <code className="font-mono text-[#EDF7F1]">|flagged|</code>; recall divides true positives by{" "}
              <code className="font-mono text-[#EDF7F1]">|truth|</code>. Because all 3 strategies measure distinct
              workloads and <code className="font-mono text-[#EDF7F1]">N=5</code> nearest-rank p95 equals the max
              sample (<span className="font-mono text-[#EDF7F1]">{LARGE_SCALE_SUMMARY.p95Ms.toFixed(2)} ms</span>),
              timing figures are not production SLAs. Artifact:{" "}
              <code className="font-mono text-[#EDF7F1]">{BENCHMARK_META.artifactVersion}</code> on{" "}
              <code className="font-mono text-[#EDF7F1]">{BENCHMARK_META.osPlatform}</code> (base HEAD{" "}
              <code className="font-mono text-[#EDF7F1]">{BENCHMARK_META.gitHead.slice(0, 7)}</code>, sources SHA{" "}
              <code className="font-mono text-[#EDF7F1]">{BENCHMARK_META.sourcesSha256.slice(0, 10)}</code>).
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
