import { ArrowRight, ExternalLink, Terminal } from "lucide-react";
import { HeroGraph } from "./HeroGraph";

export function HeroSection() {
  return (
    <section id="top" className="reval-grid-bg border-b border-[#1E352D]">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 sm:py-16 lg:px-8 lg:py-20">
        <div className="grid gap-10 lg:grid-cols-12 lg:items-center">
          <div className="min-w-0 lg:col-span-6">
            <p className="inline-flex flex-wrap items-center gap-2 font-mono text-xs font-medium tracking-wider text-[#55E6A5]">
              <span>CONTEXT INTEGRITY INFRASTRUCTURE</span>
              <span aria-hidden="true" className="text-[#2E5245]">
                /
              </span>
              <span className="text-[#A5BBAE]">APACHE-2.0 · RELATE BY NEO4J</span>
            </p>

            <h1 className="hero-title mt-4 font-bold text-[#EDF7F1]">
              The world changes. Your agent&apos;s memory should too.
            </h1>

            <p className="prose-measure mt-5 text-base leading-relaxed text-[#A5BBAE] sm:text-lg">
              <strong className="font-semibold text-[#EDF7F1]">Reval</strong> is an open-source,
              local-first, graph-native context integrity platform for AI agents powered by Relate by
              Neo4j. Remembering a fact does not mean it remains applicable—detect stale knowledge,
              trace downstream consequences, enforce retrieval policies, and repair what matters.
            </p>

            <div className="mt-7 flex flex-wrap items-center gap-3.5">
              <a
                href="#quickstart"
                className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-[#55E6A5] px-5 py-3 text-sm font-semibold text-[#0B1210] hover:bg-[#72EEB7]"
              >
                <Terminal className="h-4 w-4" aria-hidden="true" />
                Get started
              </a>
              <a
                href="https://github.com/slightlybroke/reval"
                target="_blank"
                rel="noreferrer"
                className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-[#2E5245] bg-[#111C18] px-5 py-3 text-sm font-semibold text-[#EDF7F1] hover:border-[#55E6A5]"
              >
                View on GitHub
                <ExternalLink className="h-4 w-4 text-[#55E6A5]" aria-hidden="true" />
              </a>
              <a
                href="#simulation"
                className="inline-flex min-h-11 items-center gap-1.5 px-2 py-2 text-sm font-medium text-[#55E6A5] hover:text-[#72EEB7]"
              >
                Explore 11-step lifecycle
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </a>
            </div>

            <dl className="mt-8 grid grid-cols-2 gap-x-6 gap-y-3 border-t border-[#1E352D] pt-6 sm:grid-cols-3">
              <div>
                <dt className="font-mono text-[11px] uppercase tracking-wider text-[#A5BBAE]">
                  Core storage
                </dt>
                <dd className="m-0 mt-0.5 text-sm font-semibold text-[#EDF7F1]">
                  Embedded Relate (.rl)
                </dd>
              </div>
              <div>
                <dt className="font-mono text-[11px] uppercase tracking-wider text-[#A5BBAE]">
                  Execution model
                </dt>
                <dd className="m-0 mt-0.5 text-sm font-semibold text-[#EDF7F1]">
                  Deterministic (0 LLMs req.)
                </dd>
              </div>
              <div className="col-span-2 sm:col-span-1">
                <dt className="font-mono text-[11px] uppercase tracking-wider text-[#A5BBAE]">
                  Interfaces
                </dt>
                <dd className="m-0 mt-0.5 text-sm font-semibold text-[#EDF7F1]">
                  SDK · CLI · MCP · Studio
                </dd>
              </div>
            </dl>
          </div>

          <div className="min-w-0 lg:col-span-6">
            <HeroGraph />
          </div>
        </div>
      </div>
    </section>
  );
}
