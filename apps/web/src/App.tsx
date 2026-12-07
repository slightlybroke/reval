import { useEffect } from "react";
import {
  Database,
  FileSearch,
  GitBranch,
  Layers,
  ShieldCheck,
  Terminal,
  AlertCircle,
  ExternalLink,
} from "lucide-react";
import { DriftSimulation } from "./components/DriftSimulation";
import { StudioGallery } from "./components/StudioGallery";
import { QuickstartTabs } from "./components/QuickstartTabs";
import { ASSURANCE_CATEGORIES, BENCHMARK_ROWS, ROT_PROBLEMS } from "./data/content";

export function App() {
  useEffect(() => {
    const hash = window.location.hash.replace(/^#/, "");
    if (hash) {
      const target = document.getElementById(hash);
      if (target) {
        target.scrollIntoView({ behavior: "auto", block: "start" });
      }
    }
  }, []);

  return (
    <div className="min-h-dvh overflow-x-clip bg-[#0B1210] text-[#F1FAF5]">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <header className="sticky top-0 z-30 border-b border-[#1F372E] bg-[#0B1210]/92 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6 lg:px-8">
          <a
            href="#top"
            className="inline-flex min-h-11 items-center gap-2 rounded-lg px-1 no-underline"
          >
            <img
              src="./brand/logo.svg"
              alt="Reval"
              width={112}
              height={44}
              className="block h-7 w-auto sm:h-8"
            />
          </a>

          <nav
            aria-label="Primary"
            className="no-scrollbar order-3 flex w-full flex-nowrap items-center gap-0.5 overflow-x-auto sm:gap-1 md:order-2 md:w-auto"
          >
            {[
              { href: "#problems", label: "Problems" },
              { href: "#simulator", label: "Simulator" },
              { href: "#studio", label: "Studio" },
              { href: "#architecture", label: "Architecture" },
              { href: "#quickstart", label: "Quickstart" },
              { href: "#benchmarks", label: "Benchmarks" },
            ].map((item) => (
              <a
                key={item.href}
                href={item.href}
                className="inline-flex min-h-11 shrink-0 items-center whitespace-nowrap rounded-lg px-2 py-2 text-xs font-medium text-[#CFE0D9] hover:bg-[#16251F] hover:text-[#55E6A5] sm:px-2.5 sm:text-sm"
              >
                {item.label}
              </a>
            ))}
          </nav>

          <a
            href="https://github.com/slightlybroke/reval"
            target="_blank"
            rel="noreferrer"
            className="order-2 inline-flex min-h-11 items-center gap-1.5 rounded-lg border border-[#2E5245] bg-[#16251F] px-3 py-2 font-mono text-xs font-semibold text-[#F1FAF5] hover:border-[#55E6A5] md:order-3"
          >
            GitHub
            <span className="hidden sm:inline">Repository</span>
            <ExternalLink className="h-3.5 w-3.5 text-[#55E6A5]" aria-hidden="true" />
          </a>
        </div>
      </header>

      <main id="top">
        {/* Hero */}
        <section className="reval-grid-bg border-b border-[#1F372E]">
          <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6 sm:py-20 lg:px-8">
            <div className="max-w-4xl">
              <p className="inline-flex items-center gap-2 rounded-full border border-[#2E5245] bg-[#101B17] px-3.5 py-1 font-mono text-xs font-semibold tracking-wider text-[#55E6A5]">
                REMEMBER · VERIFY · EVOLVE
              </p>

              <h1 id="main-content" tabIndex={-1} className="hero-title mt-5 font-bold text-[#F1FAF5]">
                Context integrity infrastructure for AI agents.
              </h1>

              <p className="prose-measure mt-5 text-base leading-relaxed text-[#CFE0D9] sm:text-lg">
                The most dangerous failure mode in long-running agents is not missing context—it is
                context that <em className="text-[#F1FAF5]">used to be right</em>. Git governs source
                code changes. OpenTelemetry traces runtime telemetry.{" "}
                <strong className="font-semibold text-[#55E6A5]">Reval</strong> governs whether the
                claims, evidence revisions, assumptions, and executed decisions your agent relies on
                still match reality.
              </p>

              <div className="mt-8 flex flex-wrap items-center gap-3.5">
                <a
                  href="#quickstart"
                  className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-[#55E6A5] px-5 py-3 text-sm font-semibold text-[#0B1210] hover:bg-[#6DF0B7]"
                >
                  <Terminal className="h-4 w-4" aria-hidden="true" />
                  Install &amp; Run Locally
                </a>
                <a
                  href="#simulator"
                  className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-[#2E5245] bg-[#101B17] px-5 py-3 text-sm font-semibold text-[#F1FAF5] hover:border-[#55E6A5]"
                >
                  <GitBranch className="h-4 w-4 text-[#FFB66C]" aria-hidden="true" />
                  Run Interactive Drift Simulation
                </a>
              </div>
            </div>

            <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {[
                {
                  icon: Database,
                  title: "Relate Single-File .rl",
                  text: "Embedded local-first graph store with parameterized Cypher and atomic transactions.",
                },
                {
                  icon: ShieldCheck,
                  title: "Deterministic Core",
                  text: "Zero mandatory LLM calls. Propagation, contradiction checks, and strict gating run locally.",
                },
                {
                  icon: Layers,
                  title: "Discover & Assurance",
                  text: "Staged candidate extraction from Markdown/YAML/JSON/TOML plus 8 structural coverage checks.",
                },
                {
                  icon: FileSearch,
                  title: "CLI · Studio · MCP · REST",
                  text: "Single-owner IPC coordinates live file watching, web Studio, CLI commands, and MCP tools.",
                },
              ].map((card) => (
                <div
                  key={card.title}
                  className="rounded-xl border border-[#1F372E] bg-[#101B17]/95 p-4"
                >
                  <card.icon className="h-5 w-5 text-[#55E6A5]" aria-hidden="true" />
                  <h2 className="mt-3 text-sm font-semibold text-[#F1FAF5]">{card.title}</h2>
                  <p className="mt-1.5 text-xs leading-relaxed text-[#9AB4AA]">{card.text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Context Rot Problems */}
        <section id="problems" className="scroll-mt-20 mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
          <div className="max-w-3xl">
            <span className="font-mono text-xs font-semibold uppercase tracking-wider text-[#FFB66C]">
              Why Memory Fails Over Time
            </span>
            <h2 className="section-title mt-2 font-bold text-[#F1FAF5]">
              Context rot is a graph integrity problem, not a vector similarity problem
            </h2>
            <p className="prose-measure mt-3 text-sm leading-relaxed text-[#CFE0D9] sm:text-base">
              Embedding stores optimize semantic similarity cleanly, yet return high-scoring chunks
              verbatim long after specs drift, upstream invariants break, or another document
              contradicts them.
            </p>
          </div>

          <div className="mt-8 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {ROT_PROBLEMS.map((item) => (
              <article
                key={item.id}
                className="flex flex-col justify-between rounded-xl border border-[#1F372E] bg-[#101B17] p-5"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="text-base font-semibold text-[#F1FAF5]">{item.title}</h3>
                    <span
                      className={`rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-medium ${
                        item.severity === "stale"
                          ? "border-[#FFB66C]/45 bg-[#FFB66C]/12 text-[#FFB66C]"
                          : "border-[#EF6767]/45 bg-[#EF6767]/12 text-[#EF6767]"
                      }`}
                    >
                      {item.severity}
                    </span>
                  </div>
                  <p className="mt-3 text-sm leading-relaxed text-[#CFE0D9]">{item.symptom}</p>
                </div>

                <div className="mt-4 border-t border-[#1F372E] pt-3">
                  <span className="block font-mono text-[11px] uppercase tracking-wider text-[#55E6A5]">
                    Reval mechanism
                  </span>
                  <p className="mt-1 text-xs leading-relaxed text-[#9AB4AA]">
                    {item.revalMechanism}
                  </p>
                </div>
              </article>
            ))}
          </div>
        </section>

        {/* Interactive Client-Side Simulation */}
        <section
          id="simulator"
          className="scroll-mt-20 border-y border-[#1F372E] bg-[#0E1714] py-14 sm:py-16"
        >
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="mb-7 max-w-3xl">
              <span className="font-mono text-xs font-semibold uppercase tracking-wider text-[#55E6A5]">
                Interactive Walkthrough
              </span>
              <h2 className="section-title mt-2 font-bold text-[#F1FAF5]">
                Watch drift cascade selectively without full-index churn
              </h2>
              <p className="prose-measure mt-3 text-sm leading-relaxed text-[#CFE0D9] sm:text-base">
                Step through how a single source revision invalidates mandatory dependencies, spares
                informational references, blocks unsafe strict retrieval, previews downstream repair
                impact, and preserves historical executed decisions.
              </p>
            </div>

            <DriftSimulation />
          </div>
        </section>

        {/* Reval Studio Real Screenshots */}
        <section id="studio" className="scroll-mt-20 mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
          <div className="mb-7 max-w-3xl">
            <span className="font-mono text-xs font-semibold uppercase tracking-wider text-[#55E6A5]">
              Reval Studio
            </span>
            <h2 className="section-title mt-2 font-bold text-[#F1FAF5]">
              Inspect every claim, candidate, coverage gap, and repair plan visually
            </h2>
            <p className="prose-measure mt-3 text-sm leading-relaxed text-[#CFE0D9] sm:text-base">
              Served directly from FastAPI on a single local port without requiring Node.js in
              production installations. All views below are live captures from the repository dogfooding
              workspace.
            </p>
          </div>

          <StudioGallery />
        </section>

        {/* Architecture + Discover + Assurance */}
        <section
          id="architecture"
          className="scroll-mt-20 border-y border-[#1F372E] bg-[#0E1714] py-14 sm:py-16"
        >
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="grid gap-10 lg:grid-cols-12">
              <div className="min-w-0 space-y-6 lg:col-span-6">
                <div>
                  <span className="font-mono text-xs font-semibold uppercase tracking-wider text-[#55E6A5]">
                    Architecture &amp; Relate Discipline
                  </span>
                  <h2 className="section-title mt-2 font-bold text-[#F1FAF5]">
                    Why Reval embeds Relate in single-file <code className="text-[#55E6A5]">.rl</code> mode
                  </h2>
                </div>

                <p className="prose-measure text-sm leading-relaxed text-[#CFE0D9]">
                  Context integrity demands multi-hop dependency traversals, provenance revision chains,
                  and executed-decision forensics inside a portable workspace artifact teams can check in
                  or isolate per repo—without provisioning external graph databases.
                </p>

                <dl className="grid gap-3.5 sm:grid-cols-2">
                  {[
                    {
                      term: "Single-Owner Concurrency",
                      desc: "WorkspaceOwner arbitrates .rl writes while Sentinel, Studio UI, CLI, and MCP forward safely via local IPC + token.",
                    },
                    {
                      term: "Typed Dependency Semantics",
                      desc: "requires, derived_from, and constrained_by cascade staleness; supports spares claims with backup verified support; references stays isolated.",
                    },
                    {
                      term: "Bitemporal & Immutable Lineage",
                      desc: "Tracks known_at vs applicable_at alongside SUPERSEDES and HAS_REVISION edges rather than mutating history in place.",
                    },
                    {
                      term: "Non-Collapsed Quality Signals",
                      desc: "Keeps verification status distinct from freshness, confidence, authority, and query relevance—and supports explicit strict, advisory, and historical retrieval.",
                    },
                  ].map((item) => (
                    <div
                      key={item.term}
                      className="rounded-xl border border-[#1F372E] bg-[#101B17] p-4"
                    >
                      <dt className="text-sm font-semibold text-[#F1FAF5]">{item.term}</dt>
                      <dd className="m-0 mt-1.5 text-xs leading-relaxed text-[#9AB4AA]">
                        {item.desc}
                      </dd>
                    </div>
                  ))}
                </dl>

                <div className="rounded-xl border border-[#1F372E] bg-[#101B17] p-4">
                  <h3 className="text-sm font-semibold text-[#F1FAF5]">
                    Reval Discover &amp; Bounded Optional AI Extraction
                  </h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-[#CFE0D9]">
                    Deterministic rules parse Markdown headings/KV bullets/normative lines/explicit links,
                    YAML, JSON, TOML, frontmatter, and existing source revisions into staged{" "}
                    <code className="text-[#55E6A5]">ContextCandidate</code> nodes. Optional{" "}
                    <code className="text-[#55E6A5]">ContextExtractor</code> providers require explicit{" "}
                    <code className="text-[#55E6A5]">REVAL_ALLOW_EXTERNAL_LLM=1</code> opt-in for remote
                    endpoints, run behind per-call randomized XML fences (defense-in-depth only), require
                    verified quote grounding, cap confidence at <code className="text-[#55E6A5]">0.65</code>,
                    enforce source-hash freshness at promotion, and require named operator acceptance.
                  </p>
                </div>
              </div>

              <div className="min-w-0 lg:col-span-6">
                <div className="rounded-2xl border border-[#1F372E] bg-[#101B17] p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-base font-semibold text-[#F1FAF5]">
                      Reval Assurance: 8 Structural Coverage Diagnostics
                    </h3>
                    <span className="rounded border border-[#FFB66C]/45 bg-[#FFB66C]/12 px-2 py-0.5 font-mono text-[11px] text-[#FFB66C]">
                      reval assurance
                    </span>
                  </div>
                  <p className="mt-2 text-xs leading-relaxed text-[#9AB4AA]">
                    Graph traversal is only as complete as the edges and anchors recorded inside the
                    store. Reval Assurance exposes structural blind spots explicitly instead of claiming
                    completeness where dependencies are missing.
                  </p>

                  <div className="reval-table-wrap mt-4 rounded-xl border border-[#1F372E]">
                    <table>
                      <caption className="sr-only">
                        Reval Assurance diagnostic categories and target graph node kinds
                      </caption>
                      <thead className="bg-[#16251F] text-left font-mono text-[11px] uppercase tracking-wider text-[#9AB4AA]">
                        <tr>
                          <th scope="col" className="px-3 py-2.5">
                            Category
                          </th>
                          <th scope="col" className="px-3 py-2.5">
                            Node
                          </th>
                          <th scope="col" className="px-3 py-2.5">
                            What it surfaces
                          </th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#1F372E] bg-[#0B1210] text-xs">
                        {ASSURANCE_CATEGORIES.map((row) => (
                          <tr key={row.category}>
                            <th scope="row" className="px-3 py-2 text-left font-mono font-medium text-[#55E6A5]">
                              {row.category}
                            </th>
                            <td className="px-3 py-2 font-mono text-[#FFB66C]">{row.target}</td>
                            <td className="px-3 py-2 text-[#CFE0D9]">{row.meaning}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

                  <p className="mt-3 rounded-lg border border-[#2E5245] bg-[#16251F]/65 px-3 py-2 text-xs text-[#CFE0D9]">
                    <strong className="text-[#FFB66C]">Honesty guarantee: </strong>
                    Zero Assurance warnings confirm structural graph completeness inside `.rl`—never
                    the absence of undocumented external constraints in the world.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Quickstart & Multi-Surface Examples */}
        <section id="quickstart" className="scroll-mt-20 mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
          <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
            <div className="max-w-3xl">
              <span className="font-mono text-xs font-semibold uppercase tracking-wider text-[#55E6A5]">
                Developer Quickstart
              </span>
              <h2 className="section-title mt-2 font-bold text-[#F1FAF5]">
                Integrate via Python SDK, CLI, local REST API, or MCP server
              </h2>
            </div>

            <div className="flex items-start gap-2 rounded-xl border border-[#FFB66C]/45 bg-[#FFB66C]/10 px-3.5 py-2.5 text-xs text-[#F1FAF5]">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#FFB66C]" aria-hidden="true" />
              <span>
                <strong>Install status (v0.1.0):</strong> Install editable or built wheel from source
                (<code className="text-[#55E6A5]">git clone https://github.com/slightlybroke/reval.git</code>).
                PyPI distribution <code className="text-[#55E6A5]">reval-engine</code> returned HTTP 404
                (unpublished; planned) at release freeze, while <code className="text-[#55E6A5]">reval</code>{" "}
                on PyPI belongs to an unrelated package.
              </span>
            </div>
          </div>

          <QuickstartTabs />
        </section>

        {/* Measured Benchmarks & Real Agent Evaluation */}
        <section
          id="benchmarks"
          className="scroll-mt-20 border-t border-[#1F372E] bg-[#0E1714] py-14 sm:py-16"
        >
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="max-w-3xl">
              <span className="font-mono text-xs font-semibold uppercase tracking-wider text-[#55E6A5]">
                Measured Evaluation
              </span>
              <h2 className="section-title mt-2 font-bold text-[#F1FAF5]">
                ContextRotBench (5 repeats) &amp; Live Gemini CLI MCP Evaluation
              </h2>
              <p className="prose-measure mt-3 text-sm leading-relaxed text-[#CFE0D9] sm:text-base">
                Measured directly against the v0.1 codebase using{" "}
                <code className="text-[#55E6A5]">benchmarks/contextrotbench/run_benchmark.py --repeats 5</code>{" "}
                and live headless Gemini CLI MCP sessions in{" "}
                <code className="text-[#55E6A5]">examples/repo-dogfooding/</code>.
              </p>
            </div>

            <div className="reval-table-wrap mt-7 rounded-2xl border border-[#1F372E] bg-[#101B17]">
              <table>
                <caption className="border-b border-[#1F372E] px-4 py-3 text-left font-mono text-xs text-[#9AB4AA]">
                  ContextRotBench 5-repeat trial comparison (naive_retrieval vs full_refresh vs reval_selective; local Relate latency only)
                </caption>
                <thead className="bg-[#16251F] text-left font-mono text-xs uppercase tracking-wider text-[#9AB4AA]">
                  <tr>
                    <th scope="col" className="px-4 py-3">Scenario</th>
                    <th scope="col" className="px-4 py-3">Claims (GT)</th>
                    <th scope="col" className="px-4 py-3">Naive Stale Exp.</th>
                    <th scope="col" className="px-4 py-3">Full Refresh Amp.</th>
                    <th scope="col" className="px-4 py-3">Reval Prec / Rec</th>
                    <th scope="col" className="px-4 py-3">Reval Stale Exp.</th>
                    <th scope="col" className="px-4 py-3">Median / P95</th>
                    <th scope="col" className="px-4 py-3">Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1F372E] bg-[#0B1210] text-xs">
                  {BENCHMARK_ROWS.map((r) => (
                    <tr key={r.scenario} className="hover:bg-[#101B17]/80">
                      <th scope="row" className="px-4 py-2.5 text-left font-mono font-semibold text-[#F1FAF5]">
                        {r.scenario}
                      </th>
                      <td className="px-4 py-2.5 font-mono text-[#CFE0D9]">
                        {r.claims} ({r.truth})
                      </td>
                      <td className="px-4 py-2.5 font-mono text-[#EF6767]">{r.naiveExposure}</td>
                      <td className="px-4 py-2.5 font-mono text-[#FFB66C]">{r.fullAmp}</td>
                      <td className="px-4 py-2.5 font-mono text-[#55E6A5]">
                        {r.revalPrecision} / {r.revalRecall}
                      </td>
                      <td
                        className={`px-4 py-2.5 font-mono font-semibold ${
                          r.revalExposure === "0.000" ? "text-[#55E6A5]" : "text-[#FFB66C]"
                        }`}
                      >
                        {r.revalExposure}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-[#CFE0D9]">
                        {r.medianMs} / {r.p95Ms} ms
                      </td>
                      <td className="px-4 py-2.5 text-[#9AB4AA]">{r.note}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="mt-6 grid gap-5 lg:grid-cols-2">
              <div className="rounded-xl border border-[#1F372E] bg-[#101B17] p-5">
                <h3 className="text-base font-semibold text-[#F1FAF5]">
                  Live Gemini CLI + Reval MCP Session Evaluation
                </h3>
                <p className="mt-2 text-xs leading-relaxed text-[#CFE0D9]">
                  Verified with headless <code className="text-[#55E6A5]">gemini</code> 0.71.1 (
                  <code className="text-[#55E6A5]">gemini-3.5-flash-lite</code>) against the isolated{" "}
                  <code className="text-[#55E6A5]">examples/repo-dogfooding/.reval/repo_context.rl</code> store:
                </p>
                <ul className="mt-3 list-disc space-y-1.5 pl-5 text-xs text-[#CFE0D9]">
                  <li>
                    <strong className="text-[#F1FAF5]">Before drift:</strong> Total assistant turnaround{" "}
                    <code className="font-mono text-[#9AB4AA]">51,645 ms</code>; MCP control-plane execution{" "}
                    <code className="font-mono text-[#55E6A5]">77 ms</code> across 3 calls (verified{" "}
                    <code>repo_single_owner</code> + surfaced 4 Assurance gaps).
                  </li>
                  <li>
                    <strong className="text-[#F1FAF5]">After isolated AGENTS.md drift:</strong> Total turnaround{" "}
                    <code className="font-mono text-[#9AB4AA]">27,076 ms</code>; MCP calls{" "}
                    <code className="font-mono text-[#55E6A5]">152 ms</code> across 5 calls—assistant
                    withheld stale claims and surfaced remediation &amp; non-binding repair preview.
                  </li>
                </ul>
              </div>

              <div className="rounded-xl border border-[#1F372E] bg-[#101B17] p-5">
                <h3 className="text-base font-semibold text-[#F1FAF5]">
                  Measured Caveats &amp; Negative Controls
                </h3>
                <ul className="mt-3 list-disc space-y-1.5 pl-5 text-xs leading-relaxed text-[#CFE0D9]">
                  <li>
                    <strong className="text-[#F1FAF5]">Negative control honesty:</strong> In{" "}
                    <code>incomplete_dependency_coverage</code>, Reval precision is <code>1.000</code> and
                    recall is <code>0.500</code> because unmodeled dependency edges cannot be traversed
                    automatically; <code>reval assurance</code> flags the missing link as{" "}
                    <code>orphaned_context</code>.
                  </li>
                  <li>
                    <strong className="text-[#F1FAF5]">Timing scope &amp; variance:</strong> ContextRotBench
                    (<code>relate-db 1.5.0</code>, Windows 11, Python 3.12, <code>repeats=5</code>; full JSON
                    under <code>benchmarks/contextrotbench/results/v0.1.0.json</code>) measures local Relate
                    traversal + strict gating without claiming universal accuracy or real-world LLM API latency
                    guarantees; wall-clock timings vary with host OS/disk load.
                  </li>
                  <li>
                    <strong className="text-[#F1FAF5]">Model limits:</strong> Free-tier Gemini 3.1 Pro hit
                    capacity/429 in automated runs, whereas local determinism guarantees safety gating even
                    when external assistants throttle or fail.
                  </li>
                </ul>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-[#1F372E] bg-[#0B1210]">
        <div className="mx-auto flex max-w-7xl flex-col justify-between gap-6 px-4 py-10 sm:flex-row sm:items-center sm:px-6 lg:px-8">
          <div>
            <div className="flex items-center gap-2.5">
              <img src="./brand/logo.svg" alt="Reval" width={92} height={36} className="h-6 w-auto" />
              <span className="rounded border border-[#1F372E] bg-[#101B17] px-2 py-0.5 font-mono text-[11px] text-[#9AB4AA]">
                v0.1.0 · Apache-2.0
              </span>
            </div>
            <p className="mt-2 text-xs text-[#9AB4AA]">
              Context Integrity Infrastructure built on Relate by Neo4j. Knowledge that keeps up with reality.
            </p>
          </div>

          <div className="flex flex-wrap gap-4 text-xs font-medium text-[#CFE0D9]">
            <a
              href="https://github.com/slightlybroke/reval/blob/main/docs/product/vision.md"
              className="hover:text-[#55E6A5]"
            >
              Product Vision
            </a>
            <a href="https://github.com/slightlybroke/reval" className="hover:text-[#55E6A5]">
              Source Repository &amp; Docs
            </a>
            <a
              href="https://github.com/slightlybroke/reval/blob/main/LICENSE"
              className="hover:text-[#55E6A5]"
            >
              Apache-2.0 License
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
export default App;
