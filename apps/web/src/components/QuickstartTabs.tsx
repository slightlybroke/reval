import { useId, useRef, useState, type KeyboardEvent } from "react";
import { QUICKSTART_EXAMPLES } from "../data/content";
import { Check, Copy } from "lucide-react";

export function QuickstartTabs() {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const baseId = useId();

  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    const count = QUICKSTART_EXAMPLES.length;
    let next = selectedIndex;
    if (e.key === "ArrowRight") next = (selectedIndex + 1) % count;
    else if (e.key === "ArrowLeft") next = (selectedIndex - 1 + count) % count;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = count - 1;
    else return;

    e.preventDefault();
    setSelectedIndex(next);
    tabRefs.current[next]?.focus();
    tabRefs.current[next]?.scrollIntoView({ block: "nearest", inline: "nearest" });
  };

  const handleCopy = async (id: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      window.setTimeout(() => setCopiedId((cur) => (cur === id ? null : cur)), 2000);
    } catch {
      setCopiedId(null);
    }
  };

  return (
    <div className="rounded-2xl border border-[#1F372E] bg-[#101B17] p-4 sm:p-6">
      <div
        role="tablist"
        aria-label="Developer integration examples"
        onKeyDown={onKeyDown}
        className="reval-tablist"
      >
        {QUICKSTART_EXAMPLES.map((ex, idx) => {
          const isSelected = idx === selectedIndex;
          return (
            <button
              key={ex.id}
              ref={(el) => {
                tabRefs.current[idx] = el;
              }}
              type="button"
              role="tab"
              id={`${baseId}-tab-${ex.id}`}
              aria-selected={isSelected}
              tabIndex={isSelected ? 0 : -1}
              onClick={() => setSelectedIndex(idx)}
              className="reval-tab"
            >
              {ex.label}
            </button>
          );
        })}
      </div>

      {QUICKSTART_EXAMPLES.map((ex, idx) => {
        const isSelected = idx === selectedIndex;
        const copied = copiedId === ex.id;
        return (
          <div
            key={ex.id}
            role="tabpanel"
            aria-labelledby={`${baseId}-tab-${ex.id}`}
            hidden={!isSelected}
            tabIndex={isSelected ? 0 : undefined}
            className="min-w-0 pt-4"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3">
              <div>
                <span className="font-mono text-xs font-semibold text-[#55E6A5]">{ex.filename}</span>
                <p className="mt-0.5 text-sm text-[#CFE0D9]">{ex.note}</p>
              </div>
              <button
                type="button"
                onClick={() => handleCopy(ex.id, ex.code)}
                className="inline-flex min-h-11 items-center gap-1.5 rounded-lg border border-[#2E5245] bg-[#16251F] px-3.5 py-2 font-mono text-xs font-medium text-[#F1FAF5] hover:border-[#55E6A5]"
              >
                {copied ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-[#55E6A5]" aria-hidden="true" />
                    Copied
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5 text-[#9AB4AA]" aria-hidden="true" />
                    Copy snippet
                  </>
                )}
              </button>
            </div>

            <pre className="m-0 overflow-x-auto rounded-xl border border-[#1F372E] bg-[#070C0A] p-4 font-mono text-xs leading-relaxed text-[#CFE0D9] sm:text-sm">
              <code>{ex.code}</code>
            </pre>
          </div>
        );
      })}

      <div className="sr-only" aria-live="polite">
        {copiedId ? `Copied ${copiedId} code example to clipboard.` : ""}
      </div>
    </div>
  );
}
