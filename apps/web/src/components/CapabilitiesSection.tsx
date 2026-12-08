import { useState } from "react";
import { CheckCircle2, Layers, Terminal } from "lucide-react";
import { LIFECYCLE_CAPABILITIES } from "../data/content";

export function CapabilitiesSection() {
  const [selectedId, setSelectedId] = useState(LIFECYCLE_CAPABILITIES[0].id);
  const current =
    LIFECYCLE_CAPABILITIES.find((s) => s.id === selectedId) ?? LIFECYCLE_CAPABILITIES[0];

  return (
    <section
      id="lifecycle"
      aria-labelledby="lifecycle-heading"
      className="border-b border-[#1E352D] py-16 lg:py-24"
    >
      <div className="mx-auto max-w-[82rem] px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl">
          <p className="font-mono text-xs uppercase tracking-[0.14em] text-[#55E6A5]">
            Core Capabilities · 8-Stage Integrity Lifecycle
          </p>
          <h2 id="lifecycle-heading" className="section-title mt-3 font-semibold text-[#EDF7F1]">
            Deterministic graph governance from discovery to bitemporal audit.
          </h2>
          <p className="prose-measure mt-3 text-sm leading-relaxed text-[#A5BBAE] sm:text-base">
            Every stage is inspectable, reproducible without a mandatory LLM, and anchored to
            immutable evidence revisions and typed Relate graph relationships.
          </p>
        </div>

        <div className="mt-10 grid gap-6 lg:grid-cols-12">
          {/* Interactive stage rail */}
          <div
            role="tablist"
            aria-label="Reval integrity lifecycle stages"
            className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:col-span-4 lg:grid-cols-1"
          >
            {LIFECYCLE_CAPABILITIES.map((stage) => {
              const active = stage.id === current.id;
              return (
                <button
                  key={stage.id}
                  id={`cap-tab-${stage.id}`}
                  role="tab"
                  type="button"
                  aria-selected={active}
                  aria-controls={`cap-panel-${stage.id}`}
                  onClick={() => setSelectedId(stage.id)}
                  className={`flex min-h-12 items-center justify-between gap-2 rounded-xl border px-3.5 py-2.5 text-left transition ${
                    active
                      ? "border-[#55E6A5] bg-[#16251F] text-[#EDF7F1]"
                      : "border-[#1E352D] bg-[#111C18] text-[#A5BBAE] hover:border-[#2E5245] hover:text-[#EDF7F1]"
                  }`}
                >
                  <div className="min-w-0">
                    <span
                      className={`block font-mono text-[11px] ${
                        active ? "text-[#55E6A5]" : "text-[#7D9487]"
                      }`}
                    >
                      {stage.step} · {stage.verb.toUpperCase()}
                    </span>
                    <span className="mt-0.5 block truncate text-xs font-medium sm:text-sm">
                      {stage.title}
                    </span>
                  </div>
                </button>
              );
            })}
          </div>

          {/* Detail Inspector */}
          <div
            id={`cap-panel-${current.id}`}
            role="tabpanel"
            aria-labelledby={`cap-tab-${current.id}`}
            className="flex min-w-0 flex-col justify-between rounded-2xl border border-[#1E352D] bg-[#111C18] p-5 sm:p-7 lg:col-span-8"
          >
            <div>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1E352D] pb-4">
                <div className="flex items-center gap-2.5">
                  <span className="inline-flex size-8 items-center justify-center rounded-lg border border-[#55E6A5]/40 bg-[#55E6A5]/10 font-mono text-xs font-semibold text-[#55E6A5]">
                    {current.step}
                  </span>
                  <div>
                    <span className="font-mono text-xs uppercase tracking-wider text-[#55E6A5]">
                      {current.verb}
                    </span>
                    <h3 className="text-lg font-semibold text-[#EDF7F1] sm:text-xl">
                      {current.title}
                    </h3>
                  </div>
                </div>
                <span className="inline-flex items-center gap-1.5 rounded-md border border-[#1E352D] bg-[#0B1210] px-2.5 py-1 font-mono text-[11px] text-[#A5BBAE]">
                  <Terminal className="size-3.5 text-[#55E6A5]" aria-hidden="true" />
                  {current.surface}
                </span>
              </div>

              <p className="mt-4 text-sm leading-relaxed text-[#EDF7F1] sm:text-base">
                {current.summary}
              </p>

              <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-[#55E6A5]/25 bg-[#55E6A5]/6 px-4 py-3 text-sm text-[#A5BBAE]">
                <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-[#55E6A5]" aria-hidden="true" />
                <span>{current.guarantee}</span>
              </div>
            </div>

            {/* Code / Cypher / Artifact Fragment */}
            <div className="mt-6 overflow-hidden rounded-xl border border-[#1E352D] bg-[#070D0B]">
              <div className="flex items-center justify-between border-b border-[#1E352D] bg-[#0B1210] px-4 py-2">
                <span className="inline-flex items-center gap-1.5 font-mono text-xs text-[#A5BBAE]">
                  <Layers className="size-3.5 text-[#55E6A5]" aria-hidden="true" />
                  {current.artifactTitle}
                </span>
                <span className="font-mono text-[11px] text-[#7D9487]">deterministic model</span>
              </div>
              <pre className="overflow-x-auto p-4 font-mono text-xs leading-relaxed text-[#EDF7F1]">
                <code>{current.artifactCode}</code>
              </pre>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
