# Reval Public Product Website (`apps/web`)

Standalone static landing site for Reval, separated completely from any writable local Reval control plane or Relate workspace.

## What It Renders

- Visual identity matching Reval Studio (`#0B1210` Graphite, `#55E6A5` Reval Mint, `#FFB66C` Amber, `#EF6767` Coral, Geist UI, JetBrains Mono).
- Client-side interactive source-drift walkthrough clearly labeled as a deterministic browser simulation.
- Captured screenshots of Reval Studio views (`public/screenshots/studio-*.png`).
- Source-installation quickstart (`v0.1.0`), Python SDK / CLI / MCP / REST examples, Reval Assurance coverage summary, and verified `ContextRotBench` + Gemini CLI evaluation results.

## Local Preview & Static Build

```bash
cd apps/web
npm install
npm run dev       # Vite dev server on http://localhost:5174
npm run build     # Outputs deployable static files into apps/web/dist/
npm run preview
```

Deploy the compiled `apps/web/dist/` folder to any static host (GitHub Pages, Cloudflare Pages, Netlify, S3, or Nginx). No Node.js runtime or backend process is required after `npm run build`.
