import { HardDrive, LockKeyhole, Scale, ServerOff } from "lucide-react";

const PILLARS = [
  {
    icon: ServerOff,
    title: "Zero mandatory cloud or DB daemon",
    body: "Workspaces live in one portable Relate .rl file orchestrated by WorkspaceOwner (Dedicated Database Owner Thread)—no Docker stack, external SaaS lock-in, or background Postgres cluster needed.",
  },
  {
    icon: HardDrive,
    title: "Deterministic core with zero mandatory LLM",
    body: "Section hashing, BFS invalidation traversal, strict/advisory/historical queries, eight Assurance diagnostic categories, and repair candidate diffs execute locally and deterministically.",
  },
  {
    icon: LockKeyhole,
    title: "Defense-in-depth trust boundaries",
    body: "Optional AI extraction uses explicit external-provider opt-in, source-grounding checks, bounded confidence, and actor-attributed acceptance—reducing risk without guaranteeing semantic correctness, human identity verification, or immunity to adversarial source text.",
  },
  {
    icon: Scale,
    title: "Apache-2.0 open source on Relate",
    body: "Honest about v0.1.0 scope: secret-path exclusions do not inspect ordinary prose for pasted secrets, and multi-writer servers or Reval Cloud remain roadmap items.",
  },
];

export function PhilosophySection() {
  return (
    <section
      id="philosophy"
      aria-labelledby="philosophy-heading"
      className="border-b border-[#1E352D] py-16 lg:py-24"
    >
      <div className="mx-auto max-w-[82rem] px-4 sm:px-6 lg:px-8">
        <div className="grid gap-8 lg:grid-cols-12 lg:items-start">
          <div className="min-w-0 lg:col-span-5">
            <p className="font-mono text-xs uppercase tracking-[0.14em] text-[#55E6A5]">
              Philosophy · Local-First &amp; Open Source
            </p>
            <h2 id="philosophy-heading" className="section-title mt-3 font-semibold text-[#EDF7F1]">
              Infrastructure you can inspect, audit, and own outright.
            </h2>
            <p className="prose-measure mt-3 text-sm leading-relaxed text-[#A5BBAE] sm:text-base">
              Reval treats integrity as an engineering contract rather than black-box magic.
              Prompts and confidence heuristics never override explicit graph provenance.
            </p>
          </div>

          <div className="grid min-w-0 gap-4 sm:grid-cols-2 lg:col-span-7">
            {PILLARS.map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.title}
                  className="rounded-xl border border-[#1E352D] bg-[#111C18] p-5"
                >
                  <Icon className="size-5 text-[#55E6A5]" aria-hidden="true" />
                  <h3 className="mt-3 text-sm font-semibold text-[#EDF7F1] sm:text-base">
                    {item.title}
                  </h3>
                  <p className="mt-2 text-xs leading-relaxed text-[#A5BBAE] sm:text-sm">
                    {item.body}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
