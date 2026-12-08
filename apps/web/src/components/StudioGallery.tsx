import { useEffect, useRef, useState } from "react";
import { CheckCircle2, Monitor, X, ZoomIn } from "lucide-react";
import { STUDIO_SHOTS } from "../data/content";

export function StudioGallery() {
  const [activeId, setActiveId] = useState(STUDIO_SHOTS[0].id);
  const [lightboxOpen, setLightboxOpen] = useState(false);

  const tabRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const lightboxRef = useRef<HTMLDialogElement>(null);
  const zoomBtnRef = useRef<HTMLButtonElement>(null);
  const pointerDownOnBackdrop = useRef(false);

  const activeIndex = Math.max(
    0,
    STUDIO_SHOTS.findIndex((shot) => shot.id === activeId),
  );
  const current = STUDIO_SHOTS[activeIndex] ?? STUDIO_SHOTS[0];

  useEffect(() => {
    const dialog = lightboxRef.current;
    if (!dialog) return;
    if (lightboxOpen) {
      if (!dialog.open) dialog.showModal();
    } else if (dialog.open) {
      dialog.close();
    }
  }, [lightboxOpen]);

  function handleTabKeyDown(e: React.KeyboardEvent<HTMLButtonElement>, index: number) {
    let next = index;
    if (e.key === "ArrowRight") next = (index + 1) % STUDIO_SHOTS.length;
    else if (e.key === "ArrowLeft") next = (index - 1 + STUDIO_SHOTS.length) % STUDIO_SHOTS.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = STUDIO_SHOTS.length - 1;
    else return;

    e.preventDefault();
    setActiveId(STUDIO_SHOTS[next].id);
    tabRefs.current[next]?.focus();
  }

  return (
    <section
      id="studio"
      aria-labelledby="studio-heading"
      className="border-b border-[#1E352D] py-16 lg:py-24"
    >
      <div className="mx-auto max-w-[82rem] px-4 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-3xl">
            <p className="font-mono text-xs uppercase tracking-[0.14em] text-[#55E6A5]">
              Reval Studio · Compiled Visual Control Plane
            </p>
            <h2 id="studio-heading" className="section-title mt-3 font-semibold text-[#EDF7F1]">
              Inspect graph topology, review candidates, and simulate strict retrieval locally.
            </h2>
            <p className="prose-measure mt-3 text-sm leading-relaxed text-[#A5BBAE] sm:text-base">
              Served directly by FastAPI on <code className="font-mono text-[#EDF7F1]">127.0.0.1:8787</code>{" "}
              with zero runtime Node.js dependency. Real captured views across 7 verified Studio
              workspaces below.
            </p>
          </div>
          <span className="inline-flex items-center gap-2 rounded-lg border border-[#1E352D] bg-[#111C18] px-3 py-1.5 font-mono text-xs text-[#A5BBAE]">
            <Monitor className="size-3.5 text-[#55E6A5]" aria-hidden="true" />
            7 Verified Screenshots
          </span>
        </div>

        {/* Accessible Tabs (Modern Web Guidance) */}
        <div
          role="tablist"
          aria-label="Reval Studio workspaces"
          className="reval-tablist mt-8"
        >
          {STUDIO_SHOTS.map((shot, idx) => {
            const selected = shot.id === current.id;
            return (
              <button
                key={shot.id}
                ref={(el) => {
                  tabRefs.current[idx] = el;
                }}
                id={`studio-tab-${shot.id}`}
                role="tab"
                type="button"
                aria-selected={selected}
                aria-controls={`studio-panel-${shot.id}`}
                tabIndex={selected ? 0 : -1}
                onClick={() => setActiveId(shot.id)}
                onKeyDown={(e) => handleTabKeyDown(e, idx)}
                className="reval-tab"
              >
                {shot.label}
              </button>
            );
          })}
        </div>

        {/* Selected Studio Panel */}
        <div
          id={`studio-panel-${current.id}`}
          role="tabpanel"
          aria-labelledby={`studio-tab-${current.id}`}
          className="mt-6 grid gap-6 lg:grid-cols-12 lg:items-start"
        >
          {/* Screenshot Frame */}
          <div className="min-w-0 overflow-hidden rounded-2xl border border-[#1E352D] bg-[#070D0B] lg:col-span-8">
            <div className="flex items-center justify-between border-b border-[#1E352D] bg-[#111C18] px-4 py-2.5">
              <div className="flex items-center gap-2">
                <span className="size-2.5 rounded-full bg-[#EF6767]/70" aria-hidden="true" />
                <span className="size-2.5 rounded-full bg-[#FFB66C]/70" aria-hidden="true" />
                <span className="size-2.5 rounded-full bg-[#55E6A5]/70" aria-hidden="true" />
                <span className="ml-2 font-mono text-xs text-[#A5BBAE]">
                  Reval Studio · {current.label}
                </span>
              </div>
              <button
                ref={zoomBtnRef}
                type="button"
                onClick={() => setLightboxOpen(true)}
                aria-label={`Enlarge ${current.title} screenshot`}
                className="inline-flex min-h-9 items-center gap-1.5 rounded-lg border border-[#1E352D] bg-[#0B1210] px-2.5 text-xs font-medium text-[#EDF7F1] transition hover:border-[#55E6A5]/60 hover:text-[#55E6A5]"
              >
                <ZoomIn className="size-3.5" aria-hidden="true" />
                Enlarge
              </button>
            </div>
            <button
              type="button"
              onClick={() => setLightboxOpen(true)}
              aria-label={`Inspect ${current.title} at full size`}
              className="block w-full cursor-zoom-in bg-[#070D0B] p-0 text-left"
            >
              <img
                src={current.src}
                alt={`${current.title} screenshot in Reval Studio`}
                className="block h-auto w-full object-contain"
                loading="eager"
                decoding="async"
              />
            </button>
          </div>

          {/* Caption & Highlights */}
          <div className="min-w-0 rounded-2xl border border-[#1E352D] bg-[#111C18] p-5 sm:p-6 lg:col-span-4">
            <span className="font-mono text-xs uppercase tracking-wider text-[#55E6A5]">
              Workspace View
            </span>
            <h3 className="mt-1.5 text-lg font-semibold text-[#EDF7F1]">{current.title}</h3>
            <p className="mt-3 text-sm leading-relaxed text-[#A5BBAE]">{current.caption}</p>

            <ul className="mt-5 space-y-2.5 border-t border-[#1E352D] pt-4 text-sm text-[#EDF7F1]">
              {current.highlights.map((bullet) => (
                <li key={bullet} className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-[#55E6A5]" aria-hidden="true" />
                  <span className="text-[#A5BBAE]">{bullet}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>

      {/* Native Accessible Lightbox (<dialog>) */}
      <dialog
        ref={lightboxRef}
        aria-labelledby="lightbox-title"
        closedby="any"
        onClose={() => {
          setLightboxOpen(false);
          zoomBtnRef.current?.focus();
        }}
        onPointerDown={(e) => {
          pointerDownOnBackdrop.current = e.target === lightboxRef.current;
        }}
        onPointerUp={(e) => {
          if (pointerDownOnBackdrop.current && e.target === lightboxRef.current) {
            setLightboxOpen(false);
          }
          pointerDownOnBackdrop.current = false;
        }}
        className="reval-lightbox"
      >
        <div className="flex items-center justify-between border-b border-[#1E352D] bg-[#111C18] px-4 py-3 sm:px-5">
          <div>
            <span className="font-mono text-[11px] uppercase tracking-wider text-[#55E6A5]">
              Reval Studio · {current.label}
            </span>
            <h3 id="lightbox-title" className="text-sm font-semibold text-[#EDF7F1] sm:text-base">
              {current.title}
            </h3>
          </div>
          <button
            type="button"
            onClick={() => setLightboxOpen(false)}
            aria-label="Close enlarged screenshot"
            className="inline-flex size-11 items-center justify-center rounded-lg border border-[#1E352D] bg-[#0B1210] text-[#EDF7F1] transition hover:border-[#2E5245]"
          >
            <X className="size-5" aria-hidden="true" />
          </button>
        </div>
        <div className="bg-[#070D0B] p-3 sm:p-5">
          <img
            src={current.src}
            alt={`${current.title} full-size preview`}
            className="block h-auto w-full rounded-lg border border-[#1E352D]"
          />
          <p className="mt-3 text-xs leading-relaxed text-[#A5BBAE] sm:text-sm">
            {current.caption}
          </p>
        </div>
      </dialog>
    </section>
  );
}
