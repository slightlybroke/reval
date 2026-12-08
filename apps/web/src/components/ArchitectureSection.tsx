import { Database, Lock, ShieldCheck } from "lucide-react";
import { ASSURANCE_CATEGORIES } from "../data/content";

export function ArchitectureSection() {
  return (
    <section
      id="architecture"
      aria-labelledby="architecture-heading"
      className="border-b border-[#1E352D] py-16 lg:py-24"
    >
      <div className="mx-auto max-w-[82rem] px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl">
          <p className="font-mono text-xs uppercase tracking-[0.14em] text-[#55E6A5]">
            How Reval Works · Architecture &amp; Assurance
          </p>
          <h2 id="architecture-heading" className="section-title mt-3 font-semibold text-[#EDF7F1]">
            Single-file Relate graph at the center. Deterministic interfaces on every side.
          </h2>
          <p className="prose-measure mt-3 text-sm leading-relaxed text-[#A5BBAE] sm:text-base">
            Relate provides the persistent <code className="font-mono text-[#EDF7F1]">.rl</code> graph
            representation and parameterized Cypher storage for sources, revisions, evidence, claims,
            dependencies, decisions, and repair tasks. Reval layers a dedicated single-owner thread (
            <code className="font-mono text-[#EDF7F1]">WorkspaceOwner</code>) and deterministic
            integrity engine on top—serving standalone sessions or active HTTP/sidecar IPC clients.
          </p>
        </div>

        {/* SVG System Architecture Diagram */}
        <div className="mt-10 overflow-hidden rounded-2xl border border-[#1E352D] bg-[#070D0B] p-4 sm:p-6">
          <svg
            viewBox="0 0 920 340"
            className="h-auto w-full"
            role="img"
            aria-label="Reval architecture showing WorkspaceOwner dedicated owner thread, Integrity Engine, Relate embedded .rl storage, Sentinel watcher, and 5 Developer Interfaces"
          >
            <defs>
              <marker id="arch-arrow" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">
                <path d="M0,0 L7,3.5 L0,7 z" fill="#466859" />
              </marker>
              <marker id="arch-arrow-mint" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">
                <path d="M0,0 L7,3.5 L0,7 z" fill="#55E6A5" />
              </marker>
            </defs>

            {/* Left Column: External Reality + Sentinel */}
            <rect x="20" y="34" width="228" height="90" rx="12" fill="#111C18" stroke="#1E352D" />
            <text x="36" y="60" fill="#FFB66C" fontSize="11" fontFamily="JetBrains Mono, monospace">
              WORKSPACE SOURCES
            </text>
            <text x="36" y="82" fill="#EDF7F1" fontSize="12.5" fontWeight="600" fontFamily="Geist, sans-serif">
              Markdown, YAML, JSON, TOML
            </text>
            <text x="36" y="102" fill="#A5BBAE" fontSize="10.5" fontFamily="JetBrains Mono, monospace">
              symlink-safe · path exclusions
            </text>

            <rect x="20" y="196" width="228" height="106" rx="12" fill="#111C18" stroke="#1E352D" />
            <text x="36" y="222" fill="#55E6A5" fontSize="11" fontFamily="JetBrains Mono, monospace">
              SENTINEL + DISCOVER
            </text>
            <text x="36" y="244" fill="#EDF7F1" fontSize="12.5" fontWeight="600" fontFamily="Geist, sans-serif">
              Debounced Watch &amp; Extractor
            </text>
            <text x="36" y="264" fill="#A5BBAE" fontSize="10.5" fontFamily="JetBrains Mono, monospace">
              section SHA-256 diffing
            </text>
            <text x="36" y="282" fill="#A5BBAE" fontSize="10.5" fontFamily="JetBrains Mono, monospace">
              optional AI defense-in-depth
            </text>

            <line x1="134" y1="124" x2="134" y2="188" stroke="#55E6A5" strokeWidth="1.6" markerEnd="url(#arch-arrow-mint)" />

            {/* Center Column: WorkspaceOwner + Integrity Engine + Relate (.rl) */}
            <rect x="304" y="28" width="316" height="284" rx="16" fill="#0E1815" stroke="#2E5245" strokeWidth="1.5" />
            <text x="462" y="54" textAnchor="middle" fill="#55E6A5" fontSize="11" fontFamily="JetBrains Mono, monospace">
              SINGLE-OWNER RUNTIME BOUNDARY
            </text>

            {/* WorkspaceOwner box */}
            <rect x="320" y="70" width="284" height="54" rx="10" fill="#16251F" stroke="#55E6A5" strokeWidth="1.3" />
            <text x="462" y="92" textAnchor="middle" fill="#EDF7F1" fontSize="11.5" fontWeight="600" fontFamily="JetBrains Mono, monospace">
              WorkspaceOwner (Dedicated Owner Thread)
            </text>
            <text x="462" y="110" textAnchor="middle" fill="#A5BBAE" fontSize="9.5" fontFamily="JetBrains Mono, monospace">
              serializes queue · standalone or HTTP IPC bridge
            </text>

            {/* Deterministic Policy & Engine box */}
            <rect x="320" y="138" width="284" height="62" rx="10" fill="#16251F" stroke="#2E5245" />
            <text x="462" y="162" textAnchor="middle" fill="#EDF7F1" fontSize="12" fontWeight="600" fontFamily="JetBrains Mono, monospace">
              Deterministic Integrity Engine
            </text>
            <text x="462" y="182" textAnchor="middle" fill="#A5BBAE" fontSize="10" fontFamily="JetBrains Mono, monospace">
              BFS Impact · Policy · Repair · Assurance
            </text>

            {/* Relate Core box */}
            <rect x="320" y="214" width="284" height="82" rx="10" fill="#111C18" stroke="#55E6A5" strokeWidth="1.8" />
            <text x="462" y="238" textAnchor="middle" fill="#55E6A5" fontSize="11" fontFamily="JetBrains Mono, monospace">
              RELATE BY NEO4J (.rl FILE)
            </text>
            <text x="462" y="259" textAnchor="middle" fill="#EDF7F1" fontSize="13.5" fontWeight="700" fontFamily="Geist, sans-serif">
              Embedded Graph Representation
            </text>
            <text x="462" y="279" textAnchor="middle" fill="#A5BBAE" fontSize="10" fontFamily="JetBrains Mono, monospace">
              $param Cypher · HAS_REVISION · SUPERSEDES
            </text>

            <line x1="248" y1="248" x2="314" y2="104" stroke="#55E6A5" strokeWidth="1.7" markerEnd="url(#arch-arrow-mint)" />

            {/* Right Column: Interfaces routed via Engine / Owner boundary */}
            <rect x="688" y="34" width="214" height="46" rx="10" fill="#111C18" stroke="#1E352D" />
            <text x="706" y="61" fill="#EDF7F1" fontSize="12" fontFamily="JetBrains Mono, monospace">
              reval CLI (Python)
            </text>

            <rect x="688" y="92" width="214" height="46" rx="10" fill="#111C18" stroke="#1E352D" />
            <text x="706" y="119" fill="#EDF7F1" fontSize="12" fontFamily="JetBrains Mono, monospace">
              Python SDK (Reval)
            </text>

            <rect x="688" y="150" width="214" height="46" rx="10" fill="#111C18" stroke="#1E352D" />
            <text x="706" y="177" fill="#EDF7F1" fontSize="12" fontFamily="JetBrains Mono, monospace">
              FastAPI REST + Studio
            </text>

            <rect x="688" y="208" width="214" height="46" rx="10" fill="#111C18" stroke="#55E6A5" strokeOpacity="0.65" />
            <text x="706" y="235" fill="#55E6A5" fontSize="11.5" fontFamily="JetBrains Mono, monospace">
              MCP (15 tools · --read-only)
            </text>

            <rect x="688" y="266" width="214" height="46" rx="10" fill="#111C18" stroke="#1E352D" />
            <text x="706" y="293" fill="#EDF7F1" fontSize="12" fontFamily="JetBrains Mono, monospace">
              Bitemporal Audit View
            </text>

            <line x1="604" y1="168" x2="682" y2="57" stroke="#466859" strokeWidth="1.4" markerEnd="url(#arch-arrow)" />
            <line x1="604" y1="168" x2="682" y2="115" stroke="#466859" strokeWidth="1.4" markerEnd="url(#arch-arrow)" />
            <line x1="604" y1="168" x2="682" y2="173" stroke="#55E6A5" strokeWidth="1.6" markerEnd="url(#arch-arrow-mint)" />
            <line x1="604" y1="168" x2="682" y2="231" stroke="#55E6A5" strokeWidth="1.6" markerEnd="url(#arch-arrow-mint)" />
            <line x1="604" y1="168" x2="682" y2="289" stroke="#466859" strokeWidth="1.4" markerEnd="url(#arch-arrow)" />
          </svg>
        </div>

        {/* Key Architecture Guarantees */}
        <div className="mt-6 grid gap-4 md:grid-cols-3">
          <div className="rounded-xl border border-[#1E352D] bg-[#111C18] p-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-[#EDF7F1]">
              <Database className="size-4 text-[#55E6A5]" aria-hidden="true" />
              Single-file Relate store (.rl)
            </div>
            <p className="mt-2 text-xs leading-relaxed text-[#A5BBAE]">
              Zero server process or container orchestration required for workspace storage;
              isolated <code className="font-mono text-[#EDF7F1]">":memory:"</code> runs cleanly in tests.
            </p>
          </div>
          <div className="rounded-xl border border-[#1E352D] bg-[#111C18] p-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-[#EDF7F1]">
              <Lock className="size-4 text-[#55E6A5]" aria-hidden="true" />
              Optional Read-Only MCP + Token Auth
            </div>
            <p className="mt-2 text-xs leading-relaxed text-[#A5BBAE]">
              MCP registers 15 tools (8 read-only plus 7 mutating gated when{" "}
              <code className="font-mono text-[#EDF7F1]">--read-only</code> is passed). Mutating HTTP
              routes verify bearer tokens when <code className="font-mono text-[#EDF7F1]">REVAL_API_TOKEN</code> is set.
            </p>
          </div>
          <div className="rounded-xl border border-[#1E352D] bg-[#111C18] p-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-[#EDF7F1]">
              <ShieldCheck className="size-4 text-[#55E6A5]" aria-hidden="true" />
              No Hidden Quality Collapsing
            </div>
            <p className="mt-2 text-xs leading-relaxed text-[#A5BBAE]">
              Freshness, confidence, authority rank, and explicit lifecycle state remain separate
              dimensions rather than folding into an opaque ranking score.
            </p>
          </div>
        </div>

        {/* Reval Assurance 8-Category Table */}
        <div className="mt-10 rounded-2xl border border-[#1E352D] bg-[#111C18] p-5 sm:p-6">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <div>
              <span className="font-mono text-xs uppercase tracking-wider text-[#FFB66C]">
                Reval Assurance · Diagnostic Completeness
              </span>
              <h3 className="mt-1 text-lg font-semibold text-[#EDF7F1]">
                Eight Diagnostic Categories Surfaced Explicitly
              </h3>
            </div>
            <span className="font-mono text-xs text-[#A5BBAE]">
              reval assurance --db data/reval.rl
            </span>
          </div>
          <p className="mt-2 text-xs leading-relaxed text-[#A5BBAE] sm:text-sm">
            Because a graph can only traverse modeled dependencies, Assurance surfaces observable signs
            across eight structural categories (counts vary by workspace) rather than assuming discovery
            of hidden real-world coupling.
          </p>

          <div className="reval-table-wrap mt-4 rounded-xl border border-[#1E352D] bg-[#070D0B]">
            <table className="text-left text-xs">
              <thead className="border-b border-[#1E352D] bg-[#0B1210] font-mono text-[11px] uppercase tracking-wider text-[#A5BBAE]">
                <tr>
                  <th scope="col" className="px-4 py-3 font-medium">Category</th>
                  <th scope="col" className="px-4 py-3 font-medium">Node</th>
                  <th scope="col" className="px-4 py-3 font-medium">Structural Diagnostic</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1E352D]">
                {ASSURANCE_CATEGORIES.map((row) => (
                  <tr key={row.category} className="hover:bg-[#111C18]/70">
                    <td className="px-4 py-2.5 font-mono text-[#55E6A5]">{row.category}</td>
                    <td className="px-4 py-2.5 font-mono text-[#FFB66C]">{row.target}</td>
                    <td className="px-4 py-2.5 text-[#EDF7F1]">{row.meaning}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </section>
  );
}
