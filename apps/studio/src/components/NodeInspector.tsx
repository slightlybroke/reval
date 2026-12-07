import { X } from "lucide-react";
import type { InspectionResponse } from "../types";
import { StatusBadge } from "./StatusBadge";

interface Props {
  inspection: InspectionResponse | null;
  loading: boolean;
  error: string | null;
  onSelectId: (id: string) => void;
  onInspectSourceHistory?: (sourceId: string) => void;
  onClose: () => void;
}

export function NodeInspector({
  inspection,
  loading,
  error,
  onSelectId,
  onInspectSourceHistory,
  onClose,
}: Props) {
  if (!loading && !error && !inspection) {
    return (
      <aside
        aria-label="Provenance inspector"
        className="rounded-xl border border-[#1F372E] bg-[#101B17] p-5 text-sm text-[#9AB4AA]"
      >
        <p className="font-mono text-xs uppercase tracking-wider text-[#739085]">Provenance Inspector</p>
        <p className="mt-2">Select any claim or decision node in the graph or registry to inspect evidence, dependencies, and state transitions.</p>
      </aside>
    );
  }

  return (
    <aside
      aria-label="Provenance inspector"
      className="flex flex-col gap-4 rounded-xl border border-[#1F372E] bg-[#101B17] p-5"
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="font-mono text-xs uppercase tracking-wider text-[#739085]">
            {inspection ? `${inspection.kind} inspection` : "Provenance Inspector"}
          </p>
          {inspection && (
            <h3 className="mt-1 font-mono text-base font-semibold text-[#F1FAF5]">
              {String(inspection.record.id ?? "")}
            </h3>
          )}
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close provenance inspector"
          className="rounded-md border border-[#1F372E] p-1.5 text-[#9AB4AA] hover:border-[#2E5245] hover:text-[#F1FAF5]"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      {loading && <p className="text-sm text-[#9AB4AA]">Loading provenance...</p>}
      {error && (
        <p role="alert" className="rounded-md border border-[#7A2D33] bg-[#311518] px-3 py-2 text-xs text-[#EF6767]">
          {error}
        </p>
      )}

      {inspection && !loading && (
        <div className="flex flex-col gap-4 text-sm">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge
              status={String(
                inspection.kind === "claim"
                  ? inspection.record.status
                  : inspection.record.integrity_status
              )}
            />
            {inspection.kind === "claim" && (
              <>
                <span className="rounded bg-[#16251F] px-2 py-0.5 font-mono text-xs text-[#CFE0D9]">
                  freshness: {String(inspection.record.freshness_state ?? "unknown")}
                </span>
                <span className="rounded bg-[#16251F] px-2 py-0.5 font-mono text-xs text-[#CFE0D9]">
                  authority: {String(inspection.record.authority ?? "secondary")}
                </span>
                <span className="rounded bg-[#16251F] px-2 py-0.5 font-mono text-xs text-[#CFE0D9]">
                  confidence: {Number(inspection.record.confidence ?? 0.7).toFixed(2)}
                </span>
                <span className="rounded bg-[#16251F] px-2 py-0.5 font-mono text-xs text-[#CFE0D9]">
                  rev {String(inspection.record.revision ?? 1)}
                </span>
              </>
            )}
            {inspection.kind === "decision" && (
              <span className="rounded bg-[#16251F] px-2 py-0.5 font-mono text-xs text-[#CFE0D9]">
                execution: {String(inspection.record.execution_status ?? "proposed")}
              </span>
            )}
          </div>

          <p className="text-[#E5F2EC]">
            {String(inspection.record.statement ?? inspection.record.summary ?? "")}
          </p>

          {Boolean(inspection.record.stale_reason) && (
            <div className="rounded-lg border border-[#6F4E22] bg-[#2C2112]/60 px-3 py-2 text-xs text-[#FFB66C]">
              {String(inspection.record.stale_reason)}
            </div>
          )}

          {inspection.kind === "decision" && Boolean(inspection.record.remediated_at) && (
            <div className="rounded-lg border border-[#276B50] bg-[#122D22]/60 px-3 py-2.5 text-xs text-[#CFE0D9]">
              <div className="font-mono text-[11px] uppercase tracking-wider text-[#55E6A5]">
                Remediation Recorded · {String(inspection.record.remediated_by ?? "operator")}
              </div>
              {Boolean(inspection.record.action_taken) && (
                <p className="mt-1 font-medium text-[#F1FAF5]">
                  Action: {String(inspection.record.action_taken)}
                </p>
              )}
              {Boolean(inspection.record.remediation_note) && (
                <p className="mt-0.5 text-[#9AB4AA]">
                  Note: {String(inspection.record.remediation_note)}
                </p>
              )}
            </div>
          )}

          {inspection.evidence && inspection.evidence.length > 0 && (
            <div>
              <h4 className="font-mono text-xs uppercase tracking-wider text-[#739085]">Evidence</h4>
              <ul className="mt-1.5 flex flex-col gap-1.5">
                {inspection.evidence.map((ev) => (
                  <li
                    key={String(ev.evidence_id)}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#1F372E] bg-[#0E1814] px-3 py-2 font-mono text-xs"
                  >
                    <span className="text-[#F1FAF5]">
                      {onInspectSourceHistory ? (
                        <button
                          type="button"
                          onClick={() => onInspectSourceHistory(String(ev.source_id))}
                          className="text-[#55E6A5] hover:underline"
                        >
                          {String(ev.source_id)}
                        </button>
                      ) : (
                        String(ev.source_id)
                      )}{" "}
                      · {String(ev.revision_id)}
                      {ev.section_hint ? ` [${String(ev.section_hint)}]` : ""}
                    </span>
                    <StatusBadge status={ev.is_current_revision ? "verified" : "stale"} />
                  </li>
                ))}
              </ul>
            </div>
          )}

          {inspection.upstream_dependencies && inspection.upstream_dependencies.length > 0 && (
            <div>
              <h4 className="font-mono text-xs uppercase tracking-wider text-[#739085]">Depends On</h4>
              <ul className="mt-1.5 flex flex-col gap-1.5">
                {inspection.upstream_dependencies.map((dep, idx) => (
                  <li key={`${String(dep.id)}-${idx}`}>
                    <button
                      type="button"
                      onClick={() => onSelectId(String(dep.id))}
                      className="flex w-full items-center justify-between gap-2 rounded-lg border border-[#1F372E] bg-[#0E1814] px-3 py-2 text-left hover:border-[#2E5245]"
                    >
                      <span className="font-mono text-xs text-[#F1FAF5]">
                        [{String(dep.semantics)}] → {String(dep.id)}
                      </span>
                      <StatusBadge status={String(dep.status)} />
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {inspection.downstream_dependents && inspection.downstream_dependents.length > 0 && (
            <div>
              <h4 className="font-mono text-xs uppercase tracking-wider text-[#739085]">Downstream Dependents</h4>
              <ul className="mt-1.5 flex flex-col gap-1.5">
                {inspection.downstream_dependents.map((dep, idx) => (
                  <li key={`${String(dep.id)}-${idx}`}>
                    <button
                      type="button"
                      onClick={() => onSelectId(String(dep.id))}
                      className="flex w-full items-center justify-between gap-2 rounded-lg border border-[#1F372E] bg-[#0E1814] px-3 py-2 text-left hover:border-[#2E5245]"
                    >
                      <span className="font-mono text-xs text-[#F1FAF5]">
                        {String(dep.id)} ({String(dep.semantics)})
                      </span>
                      <StatusBadge status={String(dep.status)} />
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {inspection.used_context && inspection.used_context.length > 0 && (
            <div>
              <h4 className="font-mono text-xs uppercase tracking-wider text-[#739085]">Context Used by Decision</h4>
              <ul className="mt-1.5 flex flex-col gap-1.5">
                {inspection.used_context.map((uc, idx) => (
                  <li key={`${String(uc.claim_id)}-${idx}`}>
                    <button
                      type="button"
                      onClick={() => onSelectId(String(uc.claim_id))}
                      className="flex w-full items-center justify-between gap-2 rounded-lg border border-[#1F372E] bg-[#0E1814] px-3 py-2 text-left hover:border-[#2E5245]"
                    >
                      <span className="font-mono text-xs text-[#F1FAF5]">
                        {String(uc.claim_id)} {uc.historical ? "(historical snapshot)" : "(active)"}
                      </span>
                      <StatusBadge status={String(uc.status)} />
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {inspection.transitions && inspection.transitions.length > 0 && (
            <div>
              <h4 className="font-mono text-xs uppercase tracking-wider text-[#739085]">State Transitions</h4>
              <ol className="mt-1.5 flex flex-col gap-1.5 border-l border-[#1F372E] pl-3">
                {inspection.transitions.map((tr) => (
                  <li key={String(tr.id)} className="text-xs">
                    <div className="flex items-center justify-between gap-2 font-mono text-[#CFE0D9]">
                      <span>
                        {tr.from_status ? `${String(tr.from_status)} → ` : ""}
                        {String(tr.to_status)}
                      </span>
                      <span className="text-[#739085]">{String(tr.recorded_at ?? "").slice(0, 19)}</span>
                    </div>
                    <p className="text-[#9AB4AA]">{String(tr.reason ?? "")}</p>
                  </li>
                ))}
              </ol>
            </div>
          )}
        </div>
      )}
    </aside>
  );
}
