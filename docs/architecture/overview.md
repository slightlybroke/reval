# Reval Architecture & Design Decisions

This document summarizes the implemented architecture of Reval v0.1, anchored on [docs/product/vision.md](../product/vision.md) and [AGENTS.md](../../AGENTS.md).

---

## 1. Embedded Single-Owner Database Architecture

`relate-db` executes in-process via Rust bindings with **thread-affine connections (`threadsafety = 1`)** and exclusive single-file locking on `.rl` stores. Calling a Relate connection from another thread raises `ProgrammingError`, and opening a second connection (even `read_only=True`) while a writer holds the `.rl` file raises `OperationalError: storage locked`.

Reval enforces strict single-ownership per workspace:

- **Dedicated Database Owner Thread (`WorkspaceOwner`):** Spawns one dedicated worker thread that opens, queries, mutates inside atomic transactions, and closes the single Relate connection via a FIFO queue (`submit` / `asubmit`), allowing Relate to provide the embedded graph store underneath Reval's integrity policies.
- **Integrated server runtime (`reval serve`):** Runs on one Uvicorn worker (`workers=1`). When `--watch` is supplied, `SentinelWatcher` runs inside the same owning process and routes file updates through `WorkspaceOwner`.
- **Automatic CLI & MCP bridge:** When `reval serve` owns a `.rl` store, it persists a runtime discovery sidecar (`<db>.server.json`, gitignored) containing its local URL and ephemeral control token. CLI and MCP clients automatically detect the active server and route reads and mutations over HTTP instead of colliding on the `.rl` file lock.
- **Standalone fallback:** When no server owns the store, CLI and standalone MCP commands open the `.rl` file directly (using `read_only=True` for inspection commands and a local `WorkspaceOwner` for concurrent MCP tool calls), translating Relate lock errors into explicit `StoreLockedError` diagnostics.

---

## 2. Graph Ontology & Bitemporal Historical Semantics

Every claim carries independent integrity dimensions rather than collapsing validity into a single scalar score:

| Dimension | Representation | Notes |
| --- | --- | --- |
| **Lifecycle** | `Claim.status` (`unverified`, `verified`, `stale`, `disputed`, `revalidating`, `invalid`, `superseded`, `archived`) | Enforced by retrieval policies and repair workflows |
| **Freshness** | `Claim.freshness_state` (`fresh`, `stale`, `expired`, `unknown`) | Decoupled from confidence and authority |
| **Confidence** | `Claim.confidence` (`0.0–1.0`) | Conservative default `0.7` (`0.4` disputed, `0.45` unverified); never arbitrarily `1.0` |
| **Authority** | `Claim.authority` (`authoritative`, `secondary`, `derived`, `unverified`) | Conservative default `secondary` |
| **Scope** | `Claim.environment` | Enforced in contradiction detection and dispute resolution |

### Historical Reconstruction (`policy="historical"`)

Mutating `Claim.status` in place cannot answer what an agent believed on a past date once a claim later becomes `stale`, `superseded`, or `archived`. Reval appends:

1. **`ContextRevision` nodes (`HAS_REVISION`)** capturing immutable claim text, object value, authority, and confidence snapshots per revision.
2. **`StateTransition` nodes (`HAS_TRANSITION`)** ordered deterministically by `(recorded_at / effective_at, seq)` recording every status transition, actor, and reason.

Two historical semantics are explicitly supported:
- **`historical_mode="known_at"` (default):** Reconstructs what the agent had recorded in its graph at or before `as_of` (`recorded_at <= as_of`), including terminal historical states (`superseded`, `invalid`, `archived`).
- **`historical_mode="applicable_at"`:** Filters claims applicable in-domain at `as_of` (`valid_from <= as_of` and `valid_to IS NULL OR valid_to > as_of`) using `effective_at <= as_of` and excluding terminal records no longer applicable at `as_of`.

### Schema Migration

Opening a store in writable mode automatically runs idempotent v1 → v2 migrations in `RelateStore._migrate_legacy_records()` to backfill `freshness_state`, `confidence`, `authority`, initial `ContextRevision`, initial `StateTransition`, and `remediation_required` status on executed decisions.

---

## 3. Dependency Semantics, Disputes & Decision Remediation

- **Propagation rules:** `requires`, `derived_from`, and `constrained_by` propagate staleness via cycle-safe BFS (`visited` set); `supports` invalidates only when `_has_alternative_verified_support()` finds no remaining active source revision or `verified` `supports` claim; `references` never triggers invalidation. Claims preserved across granular section updates via `VERIFIED_AGAINST` maintain current-revision parity across `inspect()`, `analyze_impact()`, `export_graph()`, `resolve_dispute()`, and `list_sources()`.
- **Evidence-backed dispute resolution (`resolve_dispute`):** Requires non-empty `resolution_note`, non-empty `actor`, scope/subject compatibility across covered conflicts, and sufficient active evidence (`required_evidence`). Resolving a subset (`target_conflict_ids`) leaves remaining unresolved `CONTRADICTED_BY` conflicts intact and keeps the claim `disputed` until all conflicts are covered.
- **Decision integrity (`proposed` / `pending` vs `executed`):**
  - `proposed` and `pending` decisions marked `needs_review` advance `USED_CONTEXT` onto the repaired claim revision (marking the previous edge `historical = true`) and automatically recover to `verified` when all active `USED_CONTEXT` claims return to `verified`.
  - `executed` decisions preserve their original non-historical `USED_CONTEXT` links (`recorded_status`, `recorded_revision`) against the relied-upon claims and remain `remediation_required`. Repairing claims never auto-clears or rewrites an executed decision's historical basis; explicit `remediate_decision()` with actor, action taken, and note is required to record `remediated`.

---

## 4. Sentinel, API Security & MCP Isolation

- **Sentinel (`sentinel.py`):** Validates paths against `workspace_root` via `prepare_workspace_file()` (preventing traversal and symlink escapes across both local and remote `source-add`), excludes secrets (`.env*`, `*.pem`, `*.key`, `*secret*`, `*credentials*`), prunes ignored directories via `os.walk(..., followlinks=False)` (`.git`, `.venv`, `node_modules`, build directories), excludes `.rl` files and `.revalignore` patterns, debounces Windows atomic editor `tmp -> replace` writes, marks deleted sources `unavailable` (yielding `stale`, never `invalid`), and performs deterministic Markdown heading / YAML top-level key hashing when `Evidence.section_hint` is present.
- **Control-Plane API (`api.py`):** Binds `127.0.0.1:8787` by default (`--allow-remote` requires `--api-token` or `REVAL_API_TOKEN`), restricts CORS to configured localhost origins, checks `Sec-Fetch-Site` and `Origin` + `X-Reval-Client` / `X-Reval-Token` on mutations (supported consistently across CLI and MCP `--server` clients), exposes `GET /api/sources/{source_id}/revisions` for `SUPERSEDES` revision history inspection, returns JSON `404` for unknown `/api/*` or missing static assets, and bundles compiled `apps/studio/dist` into `reval/_studio_dist` so runtime execution does not require Node.js.
- **MCP Server (`mcp_server.py`):** Uses `mcp>=2.0,<3` (`MCPServer` over stdio), registers `15` `@server.tool` functions (`8` read-only inspection tools plus `7` mutating tools gated when `--read-only` is passed), sends all logging strictly to `sys.stderr`, omits unrestricted Cypher execution, checks store existence cleanly before starting read-only stdio sessions, and routes automatically via `discover_active_server` or a standalone `WorkspaceOwner` (server-connected vs standalone modes).

---

## 5. Reval Discover, Optional AI Extraction & Assurance

- **Discovery pipeline (`discovery.py`):** Deterministically extracts structured claims from Markdown (headings, tables, `Key: value` bullets, normative statements, and explicit cross-links), YAML, JSON, TOML, frontmatter, and stored `SourceRevision` nodes while reusing Sentinel secret exclusion, `.revalignore`, and root-confinement protections. Results are stored strictly as `:ContextCandidate` nodes (`status = "pending"`) so discovered assertions and proposed dependency edges never enter `strict` retrieval automatically without explicit operator approval (`accept_candidate`).
- **Bounded optional extraction:** Optional AI extraction uses defense-in-depth safeguards, including explicit external-provider opt-in (`--ai`, `REVAL_LLM_*`, and `REVAL_ALLOW_EXTERNAL_LLM=1` for remote endpoints, with `GET /api/repairs/{id}/proposal?use_ai=true` enforcing `_verify_mutation_origin`), randomized prompt delimiters, source quote-grounding checks, bounded confidence (`<= 0.65`), active source-revision hash validation on `accept_candidate`, and explicit actor-attributed acceptance. These controls reduce unsupported proposals without guaranteeing semantic correctness, authenticated human identity, or immunity to adversarial source text. Similarly, Sentinel path exclusions do not guarantee ordinary documents contain no sensitive strings.
- **Assurance diagnostics (`assurance.py`):** Evaluates eight structural diagnostic categories (`insufficient_evidence`, `orphaned_context`, `missing_source_revisions`, `unverified_dependency_candidates`, `decisions_without_context`, `unresolved_contradictions`, `sources_incomplete_anchors`, `unassessable_integrity`) and attaches an explicit completeness disclosure clarifying that structural checks do not guarantee discovery of hidden unmodeled relationships.

---

## 6. Assisted Repair Previews & Single-File Optimization Notes

- **Non-binding repair previews (`propose_repair()`):** Computes unified revision diffs (`difflib`) between prior and latest active source revisions, checks deterministic structured or single-section replacement matches (or optional grounded AI suggestions requiring human review), and runs transitive non-`references` BFS + executed/proposed `Decision` queries before committing any superseding revision.
- **Relate index discipline:** Static node labels (`:Claim`, `:Decision`, `:InvalidationEvent`, `:ResolutionEvent`) paired with single-ID equality matches leverage Relate unique property indexes without triggering full-node scans, whereas parameterized `IN $list` clauses on upstream claim IDs were intentionally avoided after profiling showed index bypasses in single-file BFS lookups.
