import { Fragment, useRef, useState } from "react";
import { Check, Copy, Terminal } from "lucide-react";
import { QUICKSTART_EXAMPLES } from "../data/content";

function highlightLine(line: string, lineIndex: number) {
  const trimmed = line.trim();
  if (trimmed.startsWith("#") || trimmed.startsWith("//")) {
    return <span className="text-[#7D9487]">{line}</span>;
  }

  // Lightweight deterministic token highlighting for strings and CLI flags without heavy deps
  const parts = line.split(/("[^"]*"|--[a-zA-Z0-9-]+|\b(?:reval|python|pip|git|uv|curl)\b)/g);
  return (
    <Fragment key={lineIndex}>
      {parts.map((part, idx) => {
        if (!part) return null;
        if (part.startsWith('"') && part.endsWith('"')) {
          return (
            <span key={idx} className="text-[#55E6A5]">
              {part}
            </span>
          );
        }
        if (part.startsWith("--")) {
          return (
            <span key={idx} className="text-[#FFB66C]">
              {part}
            </span>
          );
        }
        if (/^(reval|python|pip|git|uv|curl)$/.test(part)) {
          return (
            <span key={idx} className="font-semibold text-[#55E6A5]">
              {part}
            </span>
          );
        }
        return (
          <span key={idx} className="text-[#EDF7F1]">
            {part}
          </span>
        );
      })}
    </Fragment>
  );
}

export function QuickstartTabs() {
  const [activeId, setActiveId] = useState(QUICKSTART_EXAMPLES[0].id);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const active =
    QUICKSTART_EXAMPLES.find((tab) => tab.id === activeId) ?? QUICKSTART_EXAMPLES[0];

  function handleTabKeyDown(e: React.KeyboardEvent<HTMLButtonElement>, index: number) {
    let next = index;
    if (e.key === "ArrowRight") next = (index + 1) % QUICKSTART_EXAMPLES.length;
    else if (e.key === "ArrowLeft")
      next = (index - 1 + QUICKSTART_EXAMPLES.length) % QUICKSTART_EXAMPLES.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = QUICKSTART_EXAMPLES.length - 1;
    else return;

    e.preventDefault();
    setActiveId(QUICKSTART_EXAMPLES[next].id);
    tabRefs.current[next]?.focus();
  }

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(active.code);
      setCopiedId(active.id);
      window.setTimeout(() => {
        setCopiedId((prev) => (prev === active.id ? null : prev));
      }, 1800);
    } catch {
      // Fallback copy unavailable inside headless/restricted iframe environments
    }
  }

  const lines = active.code.split("\n");

  return (
    <section
      id="quickstart"
      aria-labelledby="quickstart-heading"
      className="border-b border-[#1E352D] py-16 lg:py-24"
    >
      <div className="mx-auto max-w-[82rem] px-4 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-3xl">
            <p className="font-mono text-xs uppercase tracking-[0.14em] text-[#55E6A5]">
              Developer Experience · Documentation &amp; Quickstart
            </p>
            <h2 id="quickstart-heading" className="section-title mt-3 font-semibold text-[#EDF7F1]">
              One integrity graph across CLI, Python, REST, MCP, and local Studio.
            </h2>
            <p className="prose-measure mt-3 text-sm leading-relaxed text-[#A5BBAE] sm:text-base">
              Verified <code className="font-mono text-[#EDF7F1]">v0.1.0</code> commands and local
              examples. Install from source today while PyPI distribution settles.
            </p>
          </div>
          <span className="inline-flex items-center gap-2 rounded-lg border border-[#1E352D] bg-[#111C18] px-3 py-1.5 font-mono text-xs text-[#FFB66C]">
            <Terminal className="size-3.5" aria-hidden="true" />
            Source Install · v0.1.0
          </span>
        </div>

        {/* Accessible 6-Tab Bar */}
        <div
          role="tablist"
          aria-label="Developer integration examples"
          className="reval-tablist mt-8"
        >
          {QUICKSTART_EXAMPLES.map((tab, idx) => {
            const selected = tab.id === active.id;
            return (
              <button
                key={tab.id}
                ref={(el) => {
                  tabRefs.current[idx] = el;
                }}
                id={`qs-tab-${tab.id}`}
                role="tab"
                type="button"
                aria-selected={selected}
                aria-controls={`qs-panel-${tab.id}`}
                tabIndex={selected ? 0 : -1}
                onClick={() => setActiveId(tab.id)}
                onKeyDown={(e) => handleTabKeyDown(e, idx)}
                className="reval-tab"
              >
                {tab.label}
              </button>
            );
          })}
        </div>

        {/* Selected Code Panel */}
        <div
          id={`qs-panel-${active.id}`}
          role="tabpanel"
          aria-labelledby={`qs-tab-${active.id}`}
          className="mt-5 overflow-hidden rounded-2xl border border-[#1E352D] bg-[#070D0B]"
        >
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#1E352D] bg-[#111C18] px-4 py-3 sm:px-5">
            <div>
              <span className="font-mono text-xs font-medium text-[#55E6A5]">
                {active.filename}
              </span>
              <p className="mt-0.5 text-xs text-[#A5BBAE]">{active.note}</p>
            </div>
            <button
              type="button"
              onClick={handleCopy}
              aria-label={`Copy ${active.label} example code`}
              className="inline-flex min-h-10 items-center gap-1.5 rounded-lg border border-[#1E352D] bg-[#0B1210] px-3 font-mono text-xs font-medium text-[#EDF7F1] transition hover:border-[#55E6A5]/60 hover:text-[#55E6A5]"
            >
              {copiedId === active.id ? (
                <>
                  <Check className="size-3.5 text-[#55E6A5]" aria-hidden="true" />
                  <span className="text-[#55E6A5]">Copied</span>
                </>
              ) : (
                <>
                  <Copy className="size-3.5" aria-hidden="true" />
                  <span>Copy</span>
                </>
              )}
            </button>
          </div>
          <pre className="overflow-x-auto p-4 font-mono text-xs leading-relaxed sm:p-5 sm:text-[13px]">
            <code>
              {lines.map((line, idx) => (
                <span key={idx} className="block">
                  {highlightLine(line, idx)}
                </span>
              ))}
            </code>
          </pre>
        </div>
      </div>
    </section>
  );
}
