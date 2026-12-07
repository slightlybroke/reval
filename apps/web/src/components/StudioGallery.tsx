import { useId, useRef, useState, type KeyboardEvent } from "react";
import { STUDIO_SHOTS } from "../data/content";
import { Check } from "lucide-react";

export function StudioGallery() {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const baseId = useId();

  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    const count = STUDIO_SHOTS.length;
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

  const active = STUDIO_SHOTS[selectedIndex];

  return (
    <div className="rounded-2xl border border-[#1F372E] bg-[#101B17] p-4 sm:p-6">
      <div
        role="tablist"
        aria-label="Reval Studio interface views"
        onKeyDown={onKeyDown}
        className="reval-tablist"
      >
        {STUDIO_SHOTS.map((shot, idx) => {
          const isSelected = idx === selectedIndex;
          return (
            <button
              key={shot.id}
              ref={(el) => {
                tabRefs.current[idx] = el;
              }}
              type="button"
              role="tab"
              id={`${baseId}-tab-${shot.id}`}
              aria-selected={isSelected}
              tabIndex={isSelected ? 0 : -1}
              onClick={() => setSelectedIndex(idx)}
              className="reval-tab"
            >
              {shot.label}
            </button>
          );
        })}
      </div>

      {STUDIO_SHOTS.map((shot, idx) => {
        const isSelected = idx === selectedIndex;
        return (
          <div
            key={shot.id}
            role="tabpanel"
            aria-labelledby={`${baseId}-tab-${shot.id}`}
            hidden={!isSelected}
            tabIndex={isSelected ? 0 : undefined}
            className="pt-5"
          >
            <div className="grid gap-6 lg:grid-cols-12 lg:items-start">
              <figure className="m-0 overflow-hidden rounded-xl border border-[#2E5245] bg-[#0B1210] lg:col-span-8">
                <img
                  src={shot.src}
                  alt={`Reval Studio screenshot: ${shot.title}`}
                  loading={idx === 0 ? "eager" : "lazy"}
                  className="block aspect-[16/10] w-full bg-[#0B1210] object-contain"
                />
                <figcaption className="border-t border-[#1F372E] bg-[#0B1210] px-4 py-2.5 font-mono text-xs text-[#9AB4AA]">
                  Captured from Reval Studio (`reval serve`) · {shot.src.replace("./", "")}
                </figcaption>
              </figure>

              <div className="min-w-0 space-y-4 lg:col-span-4">
                <div>
                  <span className="font-mono text-xs uppercase tracking-wider text-[#55E6A5]">
                    Studio Surface
                  </span>
                  <h3 className="mt-1 text-xl font-semibold text-[#F1FAF5]">{active.title}</h3>
                </div>
                <p className="text-sm leading-relaxed text-[#CFE0D9]">{active.caption}</p>
                <ul className="m-0 list-none space-y-2.5 p-0">
                  {active.highlights.map((hl) => (
                    <li key={hl} className="flex items-start gap-2.5 text-sm text-[#CFE0D9]">
                      <Check className="mt-0.5 h-4 w-4 shrink-0 text-[#55E6A5]" aria-hidden="true" />
                      <span>{hl}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
