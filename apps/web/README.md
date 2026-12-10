# Reval Public Product Website (`apps/web`)

Official production site: **https://try-reval.vercel.app/**  
Demo video: **https://youtu.be/Vp_JohfBRQ0**  
Devpost showcase: **https://devpost.com/software/reval-the-context-integrity-platform**  
Official source repository: **https://github.com/slightlybroke/reval**

Standalone static product website for **Reval v0.1.0**, physically isolated from any writable Reval backend or Relate workspace.

## Features

- Visual design system aligned with Reval Studio (`#0B1210` Graphite, `#55E6A5` Reval Mint, `#FFB66C` Amber, `#EF6767` Coral, Geist UI, JetBrains Mono).
- Interactive browser hero graph (`Baseline` / `After Drift`) and explicit `CLIENT-SIDE SIMULATION` walking through all 11 lifecycle stages from verified context to selective repair and executed-decision remediation.
- Interactive 8-stage capability inspector, accessible 7-tab Reval Studio gallery with native `<dialog>` lightbox, Relate-centered architecture diagram + Assurance diagnostic table, 6-tab developer quickstart, and native `<details>` FAQ accordion.
- Measured metrics driven programmatically from [`src/data/benchmark-v0.1.0.json`](src/data/benchmark-v0.1.0.json) alongside verified Gemini CLI MCP evaluation traces and honest negative-control results.

## Local Preview & Verification Build

```bash
cd apps/web
npm ci
npx tsc --noEmit
npm run build
npm run preview
```

## Deploying to Vercel

[`vercel.json`](vercel.json) configures Vite static output (`dist/`) for [https://try-reval.vercel.app/](https://try-reval.vercel.app/):

1. Import `https://github.com/slightlybroke/reval` in Vercel.
2. Set **Root Directory** to `apps/web`.
3. Keep the framework preset on **Vite** (`npm ci`, `npm run build`, output directory `dist`).
4. Canonical URL, OpenGraph/Twitter social card metadata, `public/sitemap.xml`, and `public/robots.txt` are pre-configured for `https://try-reval.vercel.app/`.

No Node.js runtime or Python server is required to host `apps/web/dist/`.
