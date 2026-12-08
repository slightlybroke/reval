import { AlertTriangle, CheckCircle2, FileDiff, ShieldCheck, XCircle } from "lucide-react";

export function ProblemSection() {
  return (
    <section
      id="problem"
      aria-labelledby="problem-heading"
      className="border-b border-[#1E352D] py-16 lg:py-24"
    >
      <div className="mx-auto max-w-[82rem] px-4 sm:px-6 lg:px-8">
        <div className="grid gap-10 lg:grid-cols-12 lg:items-start">
          {/* Left narrative + concrete timeline */}
          <div className="min-w-0 lg:col-span-5">
            <p className="font-mono text-xs uppercase tracking-[0.14em] text-[#FFB66C]">
              The Problem · Context Rot
            </p>
            <h2 id="problem-heading" className="section-title mt-3 font-semibold text-[#EDF7F1]">
              The silent failure isn’t missing memory. It’s context that used to be right.
            </h2>
            <p className="prose-measure mt-4 text-sm leading-relaxed text-[#A5BBAE] sm:text-base">
              Agents store specifications, derived plans, and past decisions. Days or weeks later,
              an upstream policy or API contract changes. Without typed dependency tracking, the
              agent either retrieves outdated claims at full confidence or purges unrelated context
              across the entire workspace.
            </p>

            {/* Day 1 -> Day 47 concrete spec diff */}
            <div className="mt-6 overflow-hidden rounded-xl border border-[#1E352D] bg-[#070D0B]">
              <div className="flex items-center justify-between border-b border-[#1E352D] bg-[#111C18] px-4 py-2.5">
                <div className="flex items-center gap-2 font-mono text-xs text-[#EDF7F1]">
                  <FileDiff className="size-3.5 text-[#55E6A5]" aria-hidden="true" />
                  <span>docs/auth-spec.md</span>
                </div>
                <span className="rounded bg-[#FFB66C]/15 px-2 py-0.5 font-mono text-[11px] text-[#FFB66C]">
                  Day 1 -&gt; Day 47
                </span>
              </div>
              <div className="space-y-1.5 px-4 py-3.5 font-mono text-xs">
                <div className="text-[#A5BBAE]">## Signing Policy</div>
                <div className="rounded bg-[#EF6767]/12 px-2 py-1 text-[#EF6767]">
                  - rev 1 (Day 1): Gateway signs internal JWTs with HS256 shared secret.
                </div>
                <div className="rounded bg-[#55E6A5]/12 px-2 py-1 text-[#55E6A5]">
                  + rev 2 (Day 47): Gateway rotates to asymmetric RS256 with rotating JWKS; HS256 rejected.
                </div>
              </div>
            </div>
          </div>

          {/* Right comparison table / engineering breakdown */}
          <div className="min-w-0 space-y-4 lg:col-span-7">
            <div className="rounded-xl border border-[#EF6767]/35 bg-[#111C18] p-5">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <XCircle className="size-5 shrink-0 text-[#EF6767]" aria-hidden="true" />
                  <h3 className="text-base font-semibold text-[#EDF7F1]">
                    Naive RAG / Vector Memory
                  </h3>
                </div>
                <span className="rounded-full border border-[#EF6767]/40 bg-[#EF6767]/10 px-2.5 py-0.5 font-mono text-[11px] text-[#EF6767]">
                  High Stale Exposure
                </span>
              </div>
              <p className="mt-2.5 text-sm leading-relaxed text-[#A5BBAE]">
                Matches semantic similarity on <code className="font-mono text-[#EDF7F1]">"JWT signing"</code>{" "}
                and keeps serving <code className="font-mono text-[#EDF7F1]">middleware_verifier</code>{" "}
                (HS256) with zero warning that upstream rev 2 invalidated it. On ContextRotBench{" "}
                <code className="font-mono text-[#EDF7F1]">large_graph_scale</code>, naive retrieval
                exposes all <span className="font-mono text-[#EF6767]">18 / 18</span> drifted claims
                unflagged (<span className="font-mono text-[#EF6767]">7.2%</span> overall workspace stale
                exposure vs <span className="font-mono text-[#55E6A5]">0.0%</span> with Reval).
              </p>
            </div>

            <div className="rounded-xl border border-[#FFB66C]/35 bg-[#111C18] p-5">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <AlertTriangle className="size-5 shrink-0 text-[#FFB66C]" aria-hidden="true" />
                  <h3 className="text-base font-semibold text-[#EDF7F1]">
                    Full Cache Rebuild / Blanket Invalidation
                  </h3>
                </div>
                <span className="rounded-full border border-[#FFB66C]/40 bg-[#FFB66C]/10 px-2.5 py-0.5 font-mono text-[11px] text-[#FFB66C]">
                  250 / 250 Flagged
                </span>
              </div>
              <p className="mt-2.5 text-sm leading-relaxed text-[#A5BBAE]">
                Treats every change as a global reset: flags all unrelated teams, onboarding notes,
                and independent architecture docs for re-verification—destroying working memory
                availability every time one specification section updates.
              </p>
            </div>

            <div className="rounded-xl border border-[#55E6A5]/50 bg-[#111C18] p-5 shadow-[0_0_0_1px_rgba(85,230,165,0.12)]">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <ShieldCheck className="size-5 shrink-0 text-[#55E6A5]" aria-hidden="true" />
                  <h3 className="text-base font-semibold text-[#EDF7F1]">
                    Reval Selective Dependency Integrity
                  </h3>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full border border-[#55E6A5]/45 bg-[#55E6A5]/12 px-2.5 py-0.5 font-mono text-[11px] text-[#55E6A5]">
                  <CheckCircle2 className="size-3" aria-hidden="true" />
                  92.8% Scope Reduction
                </span>
              </div>
              <p className="mt-2.5 text-sm leading-relaxed text-[#A5BBAE]">
                Walks typed <code className="font-mono text-[#EDF7F1]">DEPENDS_ON</code> chains in
                Relate: invalidates <code className="font-mono text-[#EDF7F1]">middleware_verifier</code>{" "}
                (<code className="font-mono text-[#55E6A5]">requires</code>) and flags executed decision{" "}
                <code className="font-mono text-[#EDF7F1]">dec_gateway_jwt</code> for remediation,
                while preserving unaffected <code className="font-mono text-[#EDF7F1]">references</code>{" "}
                notes and <span className="font-mono text-[#55E6A5]">232 / 250</span> unrelated claims
                verified—achieving <span className="font-mono text-[#55E6A5]">0.0%</span> stale exposure
                when dependencies are modeled.
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
