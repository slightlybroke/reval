# Changelog

All notable changes to Reval are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-07

### Added

- **Deterministic Relate Integrity Engine (`packages/core/src/reval/`):**
  - Embedded single-file `.rl` persistence (`RelateStore`) and isolated `:memory:` mode for unit testing, with strict parameterized Cypher (`$param`) execution.
  - Explicit lifecycle states (`unverified`, `verified`, `stale`, `disputed`, `revalidating`, `invalid`, `superseded`, `archived`) and separated dimensions (`freshness_state`, `confidence`, `authority`, `relevance`).
  - Typed `DEPENDS_ON` propagation semantics (`requires`, `derived_from`, `constrained_by`, `supports`, `references`), cycle-safe traversals, contradiction detection (`CONTRADICTED_BY`), and evidence-backed partial dispute resolution.
  - Bitemporal `known_at` / `applicable_at` queries, immutable `SUPERSEDES` and `HAS_REVISION` revision lineage, `StateTransition` audit history, and executed decision `remediation_required` flagging with preserved historical `USED_CONTEXT` attribution.
- **Reval Discover & Bounded Optional AI Extraction:**
  - Deterministic extraction pipeline parsing Markdown headings/tables/KV bullets/normative statements/links, YAML, JSON, TOML, frontmatter, and stored source revisions into reviewable `ContextCandidate` nodes (`reval discover`, `candidates`, `candidate-accept`, `candidate-reject`, FastAPI endpoints, and Studio Discover review view).
  - Provider-independent `ContextExtractor` protocol plus optional `OpenAICompatibleExtractor` (disabled unless explicitly configured via `--ai`, `REVAL_LLM_*`, and `REVAL_ALLOW_EXTERNAL_LLM=1` for remote endpoints) featuring randomized XML prompt delimiters (defense-in-depth), substring quote-grounding verification, `<= 0.65` confidence caps, active source-hash verification on candidate promotion (`accept_candidate`), CSRF verification on AI repair preview requests, and named-operator review requirements.
- **Reval Assurance Diagnostics:**
  - Deterministic graph coverage diagnostics (`reval assurance`, `GET /api/assurance`, `coverage_assurance` MCP tool, and Studio Assurance tab) across eight diagnostic categories (`insufficient_evidence`, `orphaned_context`, `missing_source_revisions`, `unverified_dependency_candidates`, `decisions_without_context`, `unresolved_contradictions`, `sources_incomplete_anchors`, `unassessable_integrity`) paired with explicit structural-vs-real-completeness disclosures.
- **Assisted Repair Previews:**
  - Non-binding `propose_repair()` previews (`reval repair <id> --preview`, `GET /api/repairs/{id}/proposal`, `preview_repair` MCP tool, and Studio Repairs dialog) presenting unified revision diffs, deterministic structured/section replacement suggestions, unaffected `references`, downstream cascade claims, and affected proposed/executed decisions prior to commit.
- **Single-Owner Concurrency, Sentinel, FastAPI Control Plane & Studio:**
  - Process-wide single-writer `WorkspaceOwner` arbitration with local IPC sidecar discovery (`~/.relate` and sibling `.rl.server.json`), bearer/client token verification, and `Sec-Fetch-Site`/`Origin` CSRF checks.
  - Pre-compiled React + Vite + Tailwind CSS + Cytoscape Studio UI bundled directly in `reval/_studio_dist` (no runtime Node.js needed).
  - Sentinel file monitoring (`reval watch` / `reval sync`) with symlink escape protection, `.revalignore` support, atomic editor write debouncing, and secret-file exclusions.
- **MCP Integration & Live Assistant Evaluation:**
  - 15 registered `@server.tool` stdio MCP tools (`8` read-only inspection tools + `7` mutating tools gated when `--read-only` is passed) with checked-in assistant templates (`mcp.json`, `gemini-settings.json`, `opencode.json`).
  - Repeatable guided Gemini CLI before/after-drift verification (`examples/repo-dogfooding/eval_agent_task.py` and `AGENT_EVAL_REPORT.md`), documenting both initial non-`--read-only` observations and the hardened `--read-only` + `--approval-mode plan` rerun.
- **Examples, Benchmarks & Static Landing Site:**
  - Runnable examples at `examples/coding-agent/` (`demo.py` + reproducible persistent `recording_workspace.py` with explicit simulated remediation disclosures) and `examples/repo-dogfooding/`.
  - 10-scenario reproducible `ContextRotBench` suite (`benchmarks/contextrotbench/run_benchmark.py`).
  - Standalone static product website under `apps/web/` with an explicitly labeled client-side drift simulation, real Studio screenshots, quickstart switcher, and verified benchmark tables.

### Changed

- **Large-Graph Cypher Profiling & Query Optimization:**
  - Added static Relate node labels (`:InvalidationEvent`, `:ResolutionEvent`, `:Claim`, `:Decision`) and batched `VERIFIED_AGAINST` invalidation queries inside `engine.py`, avoiding repeated full-database node scans while documenting and avoiding `IN $list` index degradation on BFS traversals.
  - Preserved original `benchmarks/contextrotbench/results/v0.1.0.json` (`140.25 ms` median / `164.89 ms` p95 on `relate-db 1.5.0`) and published `benchmarks/contextrotbench/results/v0.1.0-corrected.json` removing synthetic naive-claim unions, adding per-trial determinism checks and raw millisecond arrays (`217.76 ms` median / `222.77 ms` max across `5` isolated post-drift repeats on `large_graph_scale`).
