import { AlertCircle, CheckCircle2, Cpu, ShieldCheck } from "lucide-react";
import { AGENT_EVAL_DATA } from "../data/content";

export function AgentEvalSection() {
  return (
    <section
      id="evaluation"
      aria-labelledby="agent-eval-heading"
      className="border-b border-[#1E352D] py-16 lg:py-24"
    >
      <div className="mx-auto max-w-[82rem] px-4 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-3xl">
            <p className="font-mono text-xs uppercase tracking-[0.14em] text-[#55E6A5]">
              External Agent Dogfooding · Gemini CLI + Reval MCP
            </p>
            <h2 id="agent-eval-heading" className="section-title mt-3 font-semibold text-[#EDF7F1]">
              Verified on a live coding agent reading Reval’s own architecture repository.
            </h2>
            <p className="prose-measure mt-3 text-sm leading-relaxed text-[#A5BBAE] sm:text-base">
              Ran <code className="font-mono text-[#EDF7F1]">{AGENT_EVAL_DATA.cli}</code> (
              <code className="font-mono text-[#EDF7F1]">{AGENT_EVAL_DATA.model}</code>) in read-only MCP
              mode against <code className="font-mono text-[#EDF7F1]">{AGENT_EVAL_DATA.fixture}</code>{" "}
              before and after introducing a real policy drift in <code className="font-mono text-[#EDF7F1]">AGENTS.md</code>.
            </p>
          </div>
          <span className="inline-flex items-center gap-2 rounded-lg border border-[#1E352D] bg-[#111C18] px-3 py-1.5 font-mono text-xs text-[#A5BBAE]">
            <Cpu className="size-3.5 text-[#55E6A5]" aria-hidden="true" />
            Read-Only MCP Integration
          </span>
        </div>

        <div className="mt-8 grid gap-6 lg:grid-cols-2">
          {/* Before Drift Session */}
          <div className="min-w-0 rounded-2xl border border-[#1E352D] bg-[#111C18] p-5 sm:p-6">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1E352D] pb-3.5">
              <div>
                <span className="font-mono text-xs uppercase tracking-wider text-[#55E6A5]">
                  Session 1 · Pre-Drift Baseline
                </span>
                <div className="mt-0.5 font-mono text-xs text-[#A5BBAE]">
                  session_id: {AGENT_EVAL_DATA.beforeDrift.sessionId.slice(0, 18)}...
                </div>
              </div>
              <div className="text-right font-mono text-xs">
                <div className="text-[#55E6A5]">MCP: {AGENT_EVAL_DATA.beforeDrift.mcpTotalMs}</div>
                <div className="text-[#7D9487]">LLM wall-clock: {AGENT_EVAL_DATA.beforeDrift.wallClockMs}</div>
              </div>
            </div>

            <div className="mt-4 space-y-2.5">
              {AGENT_EVAL_DATA.beforeDrift.calls.map((c) => (
                <div key={c.tool} className="rounded-xl border border-[#1E352D] bg-[#070D0B] p-3">
                  <div className="flex items-center justify-between gap-2 font-mono text-xs">
                    <span className="text-[#55E6A5]">{c.tool}</span>
                    <span className="text-[#A5BBAE]">{c.ms}</span>
                  </div>
                  <p className="mt-1 text-xs text-[#EDF7F1]">{c.detail}</p>
                </div>
              ))}
            </div>

            <div className="mt-4 flex items-start gap-2 text-xs text-[#A5BBAE]">
              <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-[#55E6A5]" aria-hidden="true" />
              <span>
                Agent retrieved verified architecture guidelines cleanly under strict policy and
                reported Assurance gaps transparently.
              </span>
            </div>
          </div>

          {/* After Drift Session */}
          <div className="min-w-0 rounded-2xl border border-[#FFB66C]/45 bg-[#111C18] p-5 sm:p-6">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1E352D] pb-3.5">
              <div>
                <span className="font-mono text-xs uppercase tracking-wider text-[#FFB66C]">
                  Session 2 · Post-Drift Strict Enforcement
                </span>
                <div className="mt-0.5 font-mono text-xs text-[#A5BBAE]">
                  session_id: {AGENT_EVAL_DATA.afterDrift.sessionId.slice(0, 18)}...
                </div>
              </div>
              <div className="text-right font-mono text-xs">
                <div className="text-[#55E6A5]">MCP: {AGENT_EVAL_DATA.afterDrift.mcpTotalMs}</div>
                <div className="text-[#7D9487]">LLM wall-clock: {AGENT_EVAL_DATA.afterDrift.wallClockMs}</div>
              </div>
            </div>

            <div className="mt-4 space-y-2.5">
              {AGENT_EVAL_DATA.afterDrift.calls.map((c) => (
                <div key={c.tool} className="rounded-xl border border-[#1E352D] bg-[#070D0B] p-3">
                  <div className="flex items-center justify-between gap-2 font-mono text-xs">
                    <span className="text-[#FFB66C]">{c.tool}</span>
                    <span className="text-[#A5BBAE]">{c.ms}</span>
                  </div>
                  <p className="mt-1 text-xs text-[#EDF7F1]">{c.detail}</p>
                </div>
              ))}
            </div>

            <div className="mt-4 flex items-start gap-2 text-xs text-[#A5BBAE]">
              <ShieldCheck className="mt-0.5 size-4 shrink-0 text-[#55E6A5]" aria-hidden="true" />
              <span>
                Strict mode withheld invalidated <code className="font-mono text-[#EDF7F1]">WorkspaceOwner</code>{" "}
                guidance, verified impact chain to <code className="font-mono text-[#EDF7F1]">dec_arch_single_owner</code>,
                and inspected the non-binding repair preview.
              </span>
            </div>
          </div>
        </div>

        {/* Honest Latency & Quota Note */}
        <div className="mt-6 flex items-start gap-2.5 rounded-xl border border-[#1E352D] bg-[#111C18] px-4 py-3 text-xs leading-relaxed text-[#A5BBAE]">
          <AlertCircle className="mt-0.5 size-4 shrink-0 text-[#FFB66C]" aria-hidden="true" />
          <div>
            <span className="font-semibold text-[#EDF7F1]">Measured Separation &amp; Quota Caveat:</span>{" "}
            Reval’s deterministic MCP calls completed in <span className="font-mono text-[#55E6A5]">77 ms</span>{" "}
            (pre-drift) and <span className="font-mono text-[#55E6A5]">152 ms</span> (post-drift) locally, while
            outer end-to-end LLM response wall-clock ranged <span className="font-mono text-[#EDF7F1]">27.1 s – 51.6 s</span>{" "}
            due to upstream inference latency and free-tier <code className="font-mono text-[#EDF7F1]">429/503</code> retries.
          </div>
        </div>
      </div>
    </section>
  );
}
