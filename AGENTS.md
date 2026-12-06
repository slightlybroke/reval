# Reval Repository Instructions

## Product Identity
Reval is **context integrity infrastructure** for AI agents-a local-first, graph-native control plane that keeps agent knowledge aligned with changing reality. It is not a generic memory store, vector cache, or foundation model wrapper.

The canonical product specification lives at [docs/product/vision.md](docs/product/vision.md).

## Architecture & Engineering Guardrails

1. **Modular monolith first**: Keep implementation under `packages/core/src/reval/` and grow modules only as needed. Do not create empty placeholder directories.
2. **Relate graph discipline**:
   - Use **Relate** (`relate-db`) as the embedded graph engine in **single-file (`.rl`)** mode for persistent workspaces and `":memory:"` for isolated unit tests.
   - Always pass parameterized Cypher (`$param`); never interpolate values directly into Cypher query strings.
   - Preserve history using `SUPERSEDES` and `HAS_REVISION` relationships; never silently overwrite or delete historical claims or executed decisions.
3. **Dependency semantics**:
   - Treat dependency edges explicitly: `requires`, `derived_from`, and `constrained_by` propagate invalidation; `supports` invalidates only when no independent `verified` support remains; `references` records informational linkage without automatic invalidation.
4. **Deterministic core**:
   - Core dependency traversal, change detection, contradiction detection, policy gating, and selective repair must work deterministically without an LLM. LLMs may propose extraction or repair candidates, never serve as the sole authority on validity.
5. **Lifecycle & policy separation**:
   - Enforce explicit integrity states (`unverified`, `verified`, `stale`, `disputed`, `revalidating`, `invalid`, `superseded`, `archived`).
   - Keep freshness, confidence, authority, and relevance distinct rather than collapsing them into a single numeric score.
   - Retrieval policies (`strict`, `advisory`, `historical`) must gate or annotate results rather than returning stale context unflagged.
6. **Security & privacy**:
   - Never persist secrets, tokens, or connector credentials as context nodes or evidence payloads.
7. **Visual identity (Studio / UI)**:
   - Graphite `#0B1210`, Reval Mint `#55E6A5`, Amber `#FFB66C`, Coral `#EF6767`, Geist (UI), JetBrains Mono (code/data).

## Verification
- Install editable package with dev dependencies and run `pytest` after every code change.
- Ensure persistent sample store paths remain reproducible via `reval seed` and open cleanly in read-only mode.
