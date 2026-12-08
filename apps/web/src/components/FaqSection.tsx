import { useState } from "react";
import { ChevronDown } from "lucide-react";
import { FAQ_ENTRIES } from "../data/content";

export function FaqSection() {
  const [openIds, setOpenIds] = useState<Record<string, boolean>>({
    "context-rot": true,
  });

  const allExpanded = FAQ_ENTRIES.every((entry) => Boolean(openIds[entry.id]));

  function toggleAll() {
    if (allExpanded) {
      setOpenIds({});
    } else {
      const next: Record<string, boolean> = {};
      for (const entry of FAQ_ENTRIES) next[entry.id] = true;
      setOpenIds(next);
    }
  }

  return (
    <section
      id="faq"
      aria-labelledby="faq-heading"
      className="border-b border-[#1E352D] py-16 lg:py-24"
    >
      <div className="mx-auto max-w-[82rem] px-4 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-3xl">
            <p className="font-mono text-xs uppercase tracking-[0.14em] text-[#55E6A5]">
              Technical FAQ · Scope &amp; Guarantees
            </p>
            <h2 id="faq-heading" className="section-title mt-3 font-semibold text-[#EDF7F1]">
              Precise answers about what Reval v0.1.0 enforces—and what remains roadmap.
            </h2>
          </div>

          <button
            type="button"
            onClick={toggleAll}
            className="inline-flex min-h-10 items-center rounded-lg border border-[#1E352D] bg-[#111C18] px-3.5 font-mono text-xs font-medium text-[#EDF7F1] transition hover:border-[#55E6A5]/60 hover:text-[#55E6A5]"
          >
            {allExpanded ? "Collapse all" : "Expand all"}
          </button>
        </div>

        <div className="mt-8 grid items-start gap-3 lg:grid-cols-2">
          {FAQ_ENTRIES.map((entry) => {
            const isOpen = Boolean(openIds[entry.id]);
            return (
              <details
                key={entry.id}
                open={isOpen}
                onToggle={(e) => {
                  const target = e.currentTarget;
                  setOpenIds((prev) => ({
                    ...prev,
                    [entry.id]: target.open,
                  }));
                }}
                className="rounded-xl border border-[#1E352D] bg-[#111C18] transition hover:border-[#2E5245]"
              >
                <summary className="reval-faq-summary px-4 py-4 text-sm font-semibold text-[#EDF7F1] sm:px-5 sm:text-base">
                  <span>{entry.question}</span>
                  <ChevronDown
                    className="reval-faq-chevron mt-0.5 size-4 shrink-0 text-[#55E6A5]"
                    aria-hidden="true"
                  />
                </summary>
                <div className="border-t border-[#1E352D] px-4 py-3.5 text-sm leading-relaxed text-[#A5BBAE] sm:px-5">
                  {entry.answer}
                </div>
              </details>
            );
          })}
        </div>
      </div>
    </section>
  );
}
