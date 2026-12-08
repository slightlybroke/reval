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
              External Agent Integration · Guided Gemini CLI Evaluation
            </p>
            <h2 id="agent-eval-heading" className="section-title mt-3 font-semibold text-[#EDF7F1]">
              Guided integration trace with Gemini CLI reading Reval’s own documentation graph.
            </h2>
            <p className="prose-measure mt-3 text-sm leading-relaxed text-[#A5BBAE] sm:text-base">
              Ran a guided <code className="font-mono text-[#EDF7F1]">{AGENT_EVAL_DATA.cli}</code> (
              <code className="font-mono text-[#EDF7F1]">{AGENT_EVAL_DATA.model}</code>) integration trial with{" "}
              <code className="font-mono text-[#EDF7F1]">reval mcp --read-only</code> and{" "}
              <code className="font-mono text-[#EDF7F1]">--approval-mode plan</code> against an isolated workspace copy
              before and after introducing policy drift into <code className="font-mono text-[#EDF7F1]">AGENTS.md</code>.
            </p>
          </div>
          <span className="inline-flex items-center gap-2 rounded-lg border border-[#1E352D] bg-[#111C18] px-3 py-1.5 font-mono text-xs text-[#A5BBAE]">
            <Cpu className="size-3.5 text-[#55E6A5]" aria-hidden="true" />
            Enforced Read-Only MCP Run
          </span>
        </div>

        <div className="mt-8 grid gap-6 lg:grid-cols-2">
          {/* Before Drift Session */}
          <div className="min-w-0 rounded-2xl border border-[#1E352D] bg-[#111C18] p-5 sm:p-6">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1E352D] pb-3.5">
              <div>
                <span className="font-mono text-xs uppercase tracking-wider text-[#55E6A5]">
                  Phase A · Pre-Drift Baseline
                </span>
                <div className="mt-0.5 font-mono text-xs text-[#A5BBAE]">
                  session_id: {AGENT_EVAL_DATA.beforeDrift.sessionId.slice(0, 18)}...
                </div>
              </div>
              <div className="text-right font-mono text-xs">
                <div className="text-[#55E6A5]">Local MCP calls: {AGENT_EVAL_DATA.beforeDrift.mcpTotalMs}</div>
                <div className="text-[#7D9487]">Remote model turn: {AGENT_EVAL_DATA.beforeDrift.wallClockMs}</div>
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
                Instructed prompt called retrieve, inspect, and assurance tools, returning verified context and
                reporting 4 structural Assurance findings cleanly.
              </span>
            </div>
          </div>

          {/* After Drift Session */}
          <div className="min-w-0 rounded-2xl border border-[#FFB66C]/45 bg-[#111C18] p-5 sm:p-6">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1E352D] pb-3.5">
              <div>
                <span className="font-mono text-xs uppercase tracking-wider text-[#FFB66C]">
                  Phase C · Post-Drift Strict Enforcement
                </span>
                <div className="mt-0.5 font-mono text-xs text-[#A5BBAE]">
                  session_id: {AGENT_EVAL_DATA.afterDrift.sessionId.slice(0, 18)}...
                </div>
              </div>
              <div className="text-right font-mono text-xs">
                <div className="text-[#55E6A5]">Local MCP calls: {AGENT_EVAL_DATA.afterDrift.mcpTotalMs}</div>
                <div className="text-[#7D9487]">Remote model turn: {AGENT_EVAL_DATA.afterDrift.wallClockMs}</div>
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
                guidance, traced impact to <code className="font-mono text-[#EDF7F1]">dec_arch_single_owner</code>, and
                inspected the non-binding repair preview.
              </span>
            </div>
          </div>
        </div>

        {/* Controlled Scope, Latency Separation & Historical Note */}
        <div className="mt-6 flex items-start gap-2.5 rounded-xl border border-[#1E352D] bg-[#111C18] px-4 py-3 text-xs leading-relaxed text-[#A5BBAE]">
          <AlertCircle className="mt-0.5 size-4 shrink-0 text-[#FFB66C]" aria-hidden="true" />
          <div>
            <span className="font-semibold text-[#EDF7F1]">Controlled Scope &amp; Latency Separation:</span> Prompts
            explicitly instructed Gemini which MCP tools to invoke, demonstrating integration reliability rather than
            autonomous adoption or model speedup across interactions. Note that local MCP latency (
            <code className="font-mono text-[#EDF7F1]">95 ms</code> /{" "}
            <code className="font-mono text-[#EDF7F1]">242 ms</code>) remains separate from external Gemini API
            turnaround (<code className="font-mono text-[#EDF7F1]">11.99 s</code> /{" "}
            <code className="font-mono text-[#EDF7F1]">12.60 s</code>), while the initial release benchmark (
            <code className="font-mono text-[#EDF7F1]">77 ms</code> /{" "}
            <code className="font-mono text-[#EDF7F1]">152 ms</code>,{" "}
            <code className="font-mono text-[#EDF7F1]">51.6 s</code> /{" "}
            <code className="font-mono text-[#EDF7F1]">27.1 s</code> with{" "}
            <code className="font-mono text-[#EDF7F1]">503</code> retries) omitted{" "}
            <code className="font-mono text-[#EDF7F1]">--read-only</code>. Remote runs send prompts and tool outputs to
            Google&apos;s model API.
          </div>
        </div>
      </div>
    </section>
  );
}
