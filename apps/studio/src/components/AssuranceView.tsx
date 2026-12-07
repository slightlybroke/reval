import { useState } from "react";
import { AlertOctagon, Info, RefreshCw, ShieldAlert } from "lucide-react";
import type { AssuranceReport } from "../types";

interface Props {
  assurance: AssuranceReport | null;
  onRefresh: () => Promise<void>;
  onJumpToTarget: (targetId: string, targetKind: string) => void;
}

const CATEGORY_LABELS: Record<string, string> = {
  insufficient_evidence: "Insufficient Evidence",
  orphaned_context: "Orphaned Context",
  missing_source_revisions: "Missing Revisions / Unavailable Sources",
  unverified_dependency_candidates: "Unverified Dependency Candidates",
  decisions_without_context: "Decisions Without Recorded Inputs",
  unresolved_contradictions: "Unresolved Contradictions",
  sources_incomplete_anchors: "Sources With Incomplete Section Anchors",
  unassessable_integrity: "Unassessable Integrity",
};

export function AssuranceView({ assurance, onRefresh, onJumpToTarget }: Props) {
  const [selectedCat, setSelectedCat] = useState<string>("all");
  const [refreshing, setRefreshing] = useState(false);

  if (!assurance) {
    return (
      <div className="rounded-xl border border-[#1F372E] bg-[#101B17] p-8 text-sm text-[#9AB4AA]">
        Loading structural coverage diagnostics...
      </div>
    );
  }

  const metrics = assurance.observed_metrics;
  const visibleGaps = assurance.gaps.filter(
    (g) => selectedCat === "all" || g.category === selectedCat
  );

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await onRefresh();
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Reval Assurance · Coverage Diagnostics</h1>
          <p className="mt-1 text-sm text-[#9AB4AA]">
            Structural integrity coverage, missing evidence links, unanchored sources, isolated nodes, and unreviewed candidates.
          </p>
        </div>
        <button
          type="button"
          disabled={refreshing}
          onClick={() => void handleRefresh()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-[#276B50] bg-[#122D22] px-3.5 py-2 font-mono text-xs font-medium text-[#55E6A5] hover:bg-[#17392B]"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Re-run Diagnostics</span>
        </button>
      </div>

      <div
        role="note"
        className="flex items-start gap-3 rounded-xl border border-[#2E5245] bg-[#0D1814] px-4 py-3 text-xs text-[#CFE0D9]"
      >
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#55E6A5]" aria-hidden="true" />
        <div>
          <span className="font-mono font-semibold text-[#55E6A5]">
            Observed Structural Coverage vs. Real Completeness:
          </span>{" "}
          {assurance.completeness_warning}
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <div className="rounded-xl border border-[#1F372E] bg-[#101B17] p-4">
          <p className="font-mono text-xs uppercase text-[#739085]">Observed Gaps</p>
          <p className="mt-2 font-mono text-3xl font-semibold text-[#FFB66C]">
            {metrics.total_gaps ?? 0}
          </p>
          <p className="mt-1 font-mono text-[11px] text-[#EF6767]">
            {metrics.high_severity_gaps ?? 0} high severity
          </p>
        </div>
        <div className="rounded-xl border border-[#1F372E] bg-[#101B17] p-4">
          <p className="font-mono text-xs uppercase text-[#739085]">Section Anchored</p>
          <p className="mt-2 font-mono text-3xl font-semibold text-[#F1FAF5]">
            {metrics.claims_with_section_anchors ?? 0} / {metrics.active_claims ?? 0}
          </p>
          <p className="mt-1 font-mono text-[11px] text-[#9AB4AA]">claims with section_hint</p>
        </div>
        <div className="rounded-xl border border-[#1F372E] bg-[#101B17] p-4">
          <p className="font-mono text-xs uppercase text-[#739085]">Dependency Linked</p>
          <p className="mt-2 font-mono text-3xl font-semibold text-[#F1FAF5]">
            {metrics.claims_with_dependencies ?? 0} / {metrics.active_claims ?? 0}
          </p>
          <p className="mt-1 font-mono text-[11px] text-[#9AB4AA]">claims in DEPENDS_ON edges</p>
        </div>
        <div className="rounded-xl border border-[#1F372E] bg-[#101B17] p-4">
          <p className="font-mono text-xs uppercase text-[#739085]">Decisions Traced</p>
          <p className="mt-2 font-mono text-3xl font-semibold text-[#55E6A5]">
            {metrics.decisions_with_context ?? 0} / {metrics.total_decisions ?? 0}
          </p>
          <p className="mt-1 font-mono text-[11px] text-[#9AB4AA]">with USED_CONTEXT inputs</p>
        </div>
        <div className="rounded-xl border border-[#1F372E] bg-[#101B17] p-4">
          <p className="font-mono text-xs uppercase text-[#739085]">Staged Candidates</p>
          <p className="mt-2 font-mono text-3xl font-semibold text-[#F1FAF5]">
            {metrics.pending_candidates ?? 0}
          </p>
          <p className="mt-1 font-mono text-[11px] text-[#9AB4AA]">awaiting policy review</p>
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => setSelectedCat("all")}
          className={`rounded-lg border px-3 py-1 font-mono text-xs ${
            selectedCat === "all"
              ? "border-[#276B50] bg-[#122D22] text-[#55E6A5]"
              : "border-[#1F372E] bg-[#101B17] text-[#9AB4AA]"
          }`}
        >
          All ({assurance.gaps.length})
        </button>
        {Object.entries(assurance.gaps_by_category).map(([cat, count]) => (
          <button
            key={cat}
            type="button"
            onClick={() => setSelectedCat(cat)}
            className={`rounded-lg border px-3 py-1 font-mono text-xs ${
              selectedCat === cat
                ? "border-[#276B50] bg-[#122D22] text-[#55E6A5]"
                : "border-[#1F372E] bg-[#101B17] text-[#9AB4AA]"
            }`}
          >
            {CATEGORY_LABELS[cat] ?? cat} ({count})
          </button>
        ))}
      </div>

      <div className="flex flex-col gap-3">
        {visibleGaps.length === 0 ? (
          <div className="rounded-xl border border-[#276B50]/50 bg-[#101B17] p-6 text-sm text-[#55E6A5]">
            No structural gaps detected in the selected diagnostic category.
          </div>
        ) : (
          visibleGaps.map((g) => (
            <div
              key={g.gap_id}
              className={`rounded-xl border bg-[#101B17] p-4 text-xs ${
                g.severity === "high"
                  ? "border-[#7A2D33]"
                  : g.severity === "medium"
                  ? "border-[#6F4E22]"
                  : "border-[#1F372E]"
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2 font-mono">
                  {g.severity === "high" ? (
                    <ShieldAlert className="h-4 w-4 text-[#EF6767]" aria-hidden="true" />
                  ) : (
                    <AlertOctagon className="h-4 w-4 text-[#FFB66C]" aria-hidden="true" />
                  )}
                  <span
                    className={`uppercase font-semibold ${
                      g.severity === "high" ? "text-[#EF6767]" : "text-[#FFB66C]"
                    }`}
                  >
                    {g.severity}
                  </span>
                  <span className="rounded bg-[#16251F] px-2 py-0.5 text-[#CFE0D9]">
                    {CATEGORY_LABELS[g.category] ?? g.category}
                  </span>
                  <button
                    type="button"
                    onClick={() => onJumpToTarget(g.target_id, g.target_kind)}
                    className="font-semibold text-[#55E6A5] hover:underline"
                  >
                    {g.target_kind}:{g.target_id}
                  </button>
                </div>
              </div>
              <p className="mt-2 text-sm text-[#E5F2EC]">{g.explanation}</p>
              <p className="mt-1.5 font-mono text-[11px] text-[#9AB4AA]">
                Suggested action: {g.suggested_action}
              </p>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
