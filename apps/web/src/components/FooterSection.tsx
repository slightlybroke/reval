import { ArrowUpRight, Github, Terminal } from "lucide-react";

const LIVE_SITE_URL = "https://try-reval.vercel.app/";
const DEMO_VIDEO_URL = "https://youtu.be/Vp_JohfBRQ0";
const DEVPOST_URL = "https://devpost.com/software/reval-the-context-integrity-platform";
const GITHUB_REPO = "https://github.com/slightlybroke/reval";
const GITHUB_VISION = "https://github.com/slightlybroke/reval/blob/main/docs/product/vision.md";
const GITHUB_RELEASES = "https://github.com/slightlybroke/reval/blob/main/docs/releases/v0.1.0.md";
const GITHUB_LICENSE = "https://github.com/slightlybroke/reval/blob/main/LICENSE";

export function FooterSection() {
  return (
    <footer className="bg-[#070D0B] py-14 lg:py-20">
      <div className="mx-auto max-w-[82rem] px-4 sm:px-6 lg:px-8">
        {/* Final CTA Band */}
        <div className="rounded-2xl border border-[#2E5245] bg-[#111C18] p-6 sm:p-10">
          <div className="flex flex-col justify-between gap-6 lg:flex-row lg:items-center">
            <div className="max-w-2xl">
              <p className="font-mono text-xs uppercase tracking-[0.14em] text-[#55E6A5]">
                Ready for local evaluation
              </p>
              <h2 className="section-title mt-2 font-semibold text-[#EDF7F1]">
                Knowledge that keeps up with reality.
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-[#A5BBAE]">
                Clone <code className="font-mono text-[#EDF7F1]">v0.1.0</code>, initialize{" "}
                <code className="font-mono text-[#EDF7F1]">data/reval.rl</code> with{" "}
                <code className="font-mono text-[#EDF7F1]">reval seed</code>, and inspect dependency
                invalidation and strict policy gates in under two minutes.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <a
                href="#quickstart"
                className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-[#55E6A5] px-5 py-2.5 text-sm font-semibold text-[#0B1210] transition hover:bg-[#6DF0B7]"
              >
                <Terminal className="size-4" aria-hidden="true" />
                Get started
              </a>
              <a
                href={GITHUB_REPO}
                target="_blank"
                rel="noreferrer"
                className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-[#1E352D] bg-[#0B1210] px-5 py-2.5 text-sm font-medium text-[#EDF7F1] transition hover:border-[#2E5245]"
              >
                <Github className="size-4" aria-hidden="true" />
                View on GitHub
                <ArrowUpRight className="size-3.5 text-[#A5BBAE]" aria-hidden="true" />
              </a>
            </div>
          </div>
        </div>

        {/* Bottom Attribution Row */}
        <div className="mt-10 flex flex-col justify-between gap-4 border-t border-[#1E352D] pt-8 text-xs text-[#A5BBAE] sm:flex-row sm:items-center">
          <div className="flex flex-wrap items-center gap-3">
            <span className="inline-flex items-center gap-2 font-semibold text-[#EDF7F1]">
              <img src="./brand/logo.svg" alt="" width={66} height={26} className="h-5 w-auto" />
              <span>v0.1.0</span>
            </span>
            <span className="text-[#2E5245]" aria-hidden="true">|</span>
            <span>Open-source context integrity platform powered by Relate by Neo4j.</span>
          </div>

          <nav aria-label="Footer links" className="flex flex-wrap items-center gap-5">
            <a
              href={LIVE_SITE_URL}
              className="transition hover:text-[#55E6A5]"
            >
              try-reval.vercel.app
            </a>
            <a
              href={DEMO_VIDEO_URL}
              target="_blank"
              rel="noreferrer"
              className="transition hover:text-[#55E6A5]"
            >
              Demo Video
            </a>
            <a
              href={DEVPOST_URL}
              target="_blank"
              rel="noreferrer"
              className="transition hover:text-[#55E6A5]"
            >
              Devpost
            </a>
            <a
              href={GITHUB_REPO}
              target="_blank"
              rel="noreferrer"
              className="transition hover:text-[#55E6A5]"
            >
              GitHub Repository
            </a>
            <a
              href={GITHUB_RELEASES}
              target="_blank"
              rel="noreferrer"
              className="transition hover:text-[#55E6A5]"
            >
              Release Notes
            </a>
            <a
              href={GITHUB_VISION}
              target="_blank"
              rel="noreferrer"
              className="transition hover:text-[#55E6A5]"
            >
              Product Vision
            </a>
            <a
              href={GITHUB_LICENSE}
              target="_blank"
              rel="noreferrer"
              className="transition hover:text-[#55E6A5]"
            >
              Apache-2.0 License
            </a>
          </nav>
        </div>
      </div>
    </footer>
  );
}
