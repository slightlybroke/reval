<div align="center">
  <a href="#use-case">
    <img src="./assets/brand/banner.svg" alt="reval. — The Context Integrity Platform" width="100%" />
  </a>

  <p>
    <img src="https://img.shields.io/badge/Relate-Single--File%20(.rl)-55E6A5?style=flat-square&labelColor=0B1210" alt="Relate Single-File" />
    <img src="https://img.shields.io/badge/Python-3.11%2B-1E352D?style=flat-square&labelColor=0B1210" alt="Python 3.11+" />
    <img src="https://img.shields.io/badge/MCP-Stdio%20Server-1E352D?style=flat-square&labelColor=0B1210" alt="MCP Server" />
    <img src="https://img.shields.io/badge/License-Apache--2.0-1E352D?style=flat-square&labelColor=0B1210" alt="Apache-2.0 License" />
  </p>

  <p>
    <strong>Context integrity infrastructure for AI agents</strong> — keep persistent knowledge, evidence, dependencies, and decisions aligned as reality changes.
  </p>

  <p>
    <a href="#use-case">Use case</a> &nbsp;·&nbsp;
    <a href="#how-it-uses-relate">How it uses Relate</a> &nbsp;·&nbsp;
    <a href="#setup-and-run">Setup and run</a> &nbsp;·&nbsp;
    <a href="#reval-studio">Reval Studio</a> &nbsp;·&nbsp;
    <a href="#mcp-server--sentinel">MCP &amp; Sentinel</a> &nbsp;·&nbsp;
    <a href="#benchmarks--limitations">Benchmarks</a> &nbsp;·&nbsp;
    <a href="#where-the-data-lives">Where the data lives</a>
  </p>
</div>

---

## Use case

> *"The most dangerous context is not obviously wrong—it is context that used to be right."*

Long-running AI agents suffer from **context rot**: API specifications drift, policies contradict legacy configs, supporting files disappear, and executed decisions stay tethered to invalidated assumptions. Reval acts as an **embedded context integrity control plane** rather than a passive memory archive.

```mermaid
flowchart LR
    S["Source: auth-spec (v1 -> v2)"] -->|HAS_REVISION / SUPERSEDES| R["SourceRevision v2"]
    C1["Claim: ctx_auth_signing (STALE)"] -->|SUPPORTED_BY| R
    C2["Claim: ctx_token_validation (STALE)"] -->|"DEPENDS_ON (derived_from)"| C1
    C3["Claim: ctx_onboarding_ref (VERIFIED)"] -.->|"DEPENDS_ON (references)"| C1
    D["Decision: dec_gateway_jwt (REMEDIATION_REQUIRED)"] -->|USED_CONTEXT| C2
```

Instead of treating stored facts as isolated strings, Reval models **which relationships determine validity**:

| Relationship | Semantics | Integrity behavior |
| --- | --- | --- |
| `SUPPORTED_BY` · `DERIVED_FROM` | Claim → Evidence → `SourceRevision` | Updating a source supersedes its active revision; granular Markdown/YAML section matching leaves unchanged sections verified while flagging unanchored or modified sections `stale` |
| `DEPENDS_ON` (`requires`, `derived_from`, `constrained_by`) | Mandatory validity chain | Propagates staleness transitively across downstream claims via cycle-safe BFS |
| `DEPENDS_ON` (`supports`) | Alternative evidence support | Invalidates only when no independent `verified` support remains |
| `DEPENDS_ON` (`references`) | Informational citation | Recorded in impact paths **without** triggering invalidation |
| `CONTRADICTED_BY` | Conflicting `(subject, predicate, scope)` claims | Preserves both assertions as `disputed` until resolved with evidence, actor, and rationale |
| `USED_CONTEXT` | `Decision` → `Claim` | Flags `proposed`/`pending` decisions as `needs_review` (auto-recoverable) and `executed` decisions as `remediation_required` (requires explicit remediation while retaining original evidence) |

## How it uses Relate

- **Mode:** `single file`
- **Why this mode:** Reval is local-first infrastructure built to run alongside an agent without an external database server. Choosing **single-file (`.rl`)** mode stores the entire context graph—sources, revisions, claims, transitions, evidence, dependencies, decisions, and repair tasks—in one self-contained, portable artifact that can be inspected, backed up, handed off between agents, or opened in `read_only=True` mode. Because `relate-db` connections are thread-affine (`threadsafety = 1`) and `.rl` files hold an exclusive lock when opened writable, active servers route all reads and writes through a single dedicated `WorkspaceOwner` worker thread while CLI and MCP clients automatically bridge to the running server when active.

| Relate mode | Storage behavior | Role in Reval |
| --- | --- | --- |
| **In memory** (`:memory:`) | Volatile RAM graph discarded on close | Isolated unit tests (`pytest`) |
| **Directory** | Multi-file Parquet segments, WAL logs, and lock sidecars | Not used — fragments portable workspace handoffs |
| **Single file** (`.rl`) | Self-contained embedded graph file with zero daemon | **Primary workspace mode** — durable, portable, single-owner serialized |

- **What the graph models:**
  - **Nodes:** `Workspace`, `Source`, `SourceRevision`, `Evidence`, `Claim`, `ContextRevision`, `StateTransition`, `ResolutionEvent`, `Decision`, `InvalidationEvent`, and `RepairTask`.
  - **Relationships:** `BELONGS_TO`, `HAS_REVISION`, `SUPERSEDES`, `HAS_TRANSITION`, `SUPPORTED_BY`, `DERIVED_FROM`, `VERIFIED_AGAINST`, `CONTRADICTED_BY`, `DEPENDS_ON` (carrying typed `semantics`), `USED_CONTEXT`, `TRIGGERED`, `AFFECTS`, `RESOLVED_CLAIM`, `INVALIDATED_CLAIM`, and `FOR_TARGET`.
  - **Deterministic Cypher engine:** Parameterized Cypher (`$param`) enforces uniqueness constraints, runs automatic v1 → v2 schema migrations, detects contradictions, reconstructs point-in-time historical state (`known_at` and `applicable_at`), enforces `strict` / `advisory` / `historical` retrieval policies, and commits selective repairs inside atomic Relate transactions.

## Setup and run

### Prerequisites

- Python `3.11+`
- Node.js `20+` *(optional — only needed when rebuilding Studio UI sources; compiled Studio assets are packaged inside `reval-engine`)*

### 1. Install

> **Distribution status (`v0.1.0`):** Install from source in editable or wheel mode below. PyPI lookup on `2026-12-07` confirmed `reval-engine` returns HTTP `404` (unpublished; planned for a subsequent release), whereas `reval` returns HTTP `200` (held by an unrelated package). The standalone public landing site in [`apps/web/`](apps/web/README.md) documents source installation cleanly alongside planned PyPI distribution.

```bash
git clone https://github.com/slightlybroke/reval.git
cd reval
python -m venv .venv
# Windows (PowerShell): .\.venv\Scripts\Activate.ps1
# macOS / Linux:        source .venv/bin/activate
pip install -e ".[all]"
```

For development and running tests:

```bash
pip install -e ".[dev]"
pytest -v
```

*(Modular extras are also available: `pip install -e ".[api]"`, `".[sentinel]"`, or `".[mcp]"`.)*

### 2. Inspect the workspace, blast radius, and retrieval policies

Run against the pre-populated single-file Relate graph at [`data/reval.rl`](data/reval.rl):

```bash
reval health
reval discover ./docs --preview
reval assurance
reval impact auth-spec
reval repair ctx_auth_signing --preview
reval retrieve "authentication" --policy strict
reval retrieve "authentication" --policy advisory
reval retrieve "authentication" --policy historical --as-of 2026-11-15T00:00:00Z --historical-mode known_at
reval inspect dec_gateway_jwt
```

### 3. Run the examples

[`examples/coding-agent/demo.py`](examples/coding-agent/demo.py) runs a self-contained deterministic walkthrough in a temporary workspace: registering real Markdown/YAML files on disk, performing initial `strict` retrieval, modifying a source file on disk, blocking stale context while preserving `references`, repairing claims selectively, and explicitly remediating an `executed` deployment decision:

```bash
python examples/coding-agent/demo.py
```

[`examples/repo-dogfooding/`](examples/repo-dogfooding/README.md) applies Reval to its own repository documents (`AGENTS.md`, `README.md`, [`docs/product/vision.md`](docs/product/vision.md), [`docs/architecture/overview.md`](docs/architecture/overview.md), and `pyproject.toml`):

```bash
# Stage an isolated dogfooding store without mutating canonical files or data/reval.rl
python examples/repo-dogfooding/init_workspace.py

# Run a temporary-directory drift, granular section invalidation, repair, and remediation demo
python examples/repo-dogfooding/demo_drift.py
```

### 4. Launch Reval Studio

Start the single-owner FastAPI control plane and compiled Studio UI on `http://127.0.0.1:8787`:

```bash
reval serve --db data/reval.rl --port 8787
```

Optionally monitor local documentation directories simultaneously in the same owning process:

```bash
reval serve --db data/reval.rl --port 8787 --watch ./docs
```

## Reval Studio

Reval Studio ships pre-compiled inside `reval-engine` (no runtime Node.js required) and provides **Overview**, **Discover** (staged candidate review from files and revisions), **Assurance** (8 structural coverage diagnostics), **Graph Explorer**, **Context Registry**, **Sources** (with immutable `SUPERSEDES` revision history inspection), **Repairs & Disputes** (with diff + downstream blast-radius previews), **Policy Simulator**, and **Activity** views backed live by Relate.

| Workspace Overview | Interactive Graph Explorer & Blast Radius |
| --- | --- |
| ![Reval Studio Overview](./assets/screenshots/studio-overview.png) | ![Reval Studio Graph Explorer](./assets/screenshots/studio-graph.png) |

| Reval Discover Candidate Review | Reval Assurance Coverage Diagnostics |
| --- | --- |
| ![Reval Studio Discover](./assets/screenshots/studio-discover.png) | ![Reval Studio Assurance](./assets/screenshots/studio-assurance.png) |

| Connected Sources & Revision History | Repairs, Disputes & Decision Remediation |
| --- | --- |
| ![Reval Studio Sources](./assets/screenshots/studio-sources.png) | ![Reval Studio Repairs & Disputes](./assets/screenshots/studio-repairs.png) |

| Policy Retrieval Simulator |
| --- |
| ![Reval Studio Policy Simulator](./assets/screenshots/studio-simulator.png) |

*(A standalone static product website with an interactive client-side simulation is also included under [`apps/web/`](apps/web/).)*

## MCP Server & Sentinel

### Sentinel file monitoring

Ingest local files, reconcile workspace revisions, or run a standalone debounced watcher (`reval watch` excludes `.git`, `.venv`, `node_modules`, symlink escapes outside the workspace root, `.rl` database artifacts, `.env*`, keys/certificates, and `.revalignore` patterns):

```bash
reval source-add my-spec ./docs/spec.md --db demo.rl
reval sync --db demo.rl
reval watch ./docs --db demo.rl
```

When connecting to an authenticated remote `reval serve` instance, pass `--api-token` or set `REVAL_API_TOKEN`.

### MCP stdio integration

Reval exposes `context_health`, `retrieve_context`, `inspect_context`, `check_context`, `analyze_impact`, `coverage_assurance`, `list_candidates`, `preview_repair`, `remember_context`, `record_decision`, `report_change`, `request_revalidation`, `repair_context`, `resolve_dispute`, and `remediate_decision` over stdio (logging strictly to `stderr`, with no unrestricted Cypher execution tool):

```json
{
  "mcpServers": {
    "reval": {
      "command": "reval",
      "args": ["mcp", "--db", "data/reval.rl"]
    }
  }
}
```

Use `--read-only` to disable mutating MCP tools, `--standalone` to open the `.rl` file directly when no server is running, or let `reval mcp` auto-discover an active `reval serve` instance owning `data/reval.rl`. Ready-to-use dogfooding assistant configs (`mcp.json`, `gemini-settings.json`, `opencode.json`), protocol instructions, and live external Gemini CLI before/after-drift evaluation results live in [`examples/repo-dogfooding/AGENT_CONTEXT_PROTOCOL.md`](examples/repo-dogfooding/AGENT_CONTEXT_PROTOCOL.md) and [`examples/repo-dogfooding/AGENT_EVAL_REPORT.md`](examples/repo-dogfooding/AGENT_EVAL_REPORT.md).

## Architecture & Benchmarks

Detailed architecture notes live in [`docs/architecture/overview.md`](docs/architecture/overview.md).

Run [`benchmarks/contextrotbench/run_benchmark.py`](benchmarks/contextrotbench/run_benchmark.py) across all 10 graph topologies and scale scenarios (`linear_chains`, `diamond_dependencies`, `cyclic_graphs`, `independent_supports`, `non_propagating_references`, `disputed_claims`, `missing_deleted_sources`, `incomplete_dependency_coverage`, `rapid_successive_changes`, and 50-source / 250-claim `large_graph_scale` on a persistent `.rl` file):

```bash
python benchmarks/contextrotbench/run_benchmark.py --repeats 5
```

Measured 5-repeat summary (deterministic local Relate evaluation; no external LLM extraction latency included):

| Scenario (`claims`, `gt`) | Strategy | Flagged (`tp/fp/fn`) | Safe kept | Stale exposure | Precision / Recall | Context avail. | Median / p95 ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `linear_chains` (`16`, `3`) | `naive_retrieval` | `0` (`0/0/3`) | `13` | `0.1875` | `0.0000 / 0.0000` | `1.0000` | `2.29 / 3.23` |
| `linear_chains` (`16`, `3`) | `full_refresh` | `16` (`3/13/0`) | `0` | `0.0000` | `0.1875 / 1.0000` | `0.0000` | `1.89 / 2.70` |
| `linear_chains` (`16`, `3`) | `reval_selective` | `3` (`3/0/0`) | `13` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `21.61 / 24.93` |
| `diamond_dependencies` (`6`, `4`) | `reval_selective` | `4` (`4/0/0`) | `2` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `26.33 / 28.16` |
| `cyclic_graphs` (`4`, `3`) | `reval_selective` | `3` (`3/0/0`) | `1` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `24.28 / 35.36` |
| `independent_supports` (`5`, `2`) | `reval_selective` | `2` (`2/0/0`) | `3` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `33.77 / 42.33` |
| `non_propagating_references` (`4`, `2`) | `reval_selective` | `2` (`2/0/0`) | `2` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `14.35 / 17.73` |
| `disputed_claims` (`3`, `2`) | `reval_selective` | `2` (`2/0/0`) | `1` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `9.56 / 10.42` |
| `missing_deleted_sources` (`3`, `2`) | `reval_selective` | `2` (`2/0/0`) | `1` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `14.05 / 16.16` |
| `incomplete_dependency_coverage` (`3`, `2`) | `reval_selective` | `1` (`1/0/1`) | `1` | `0.5000` | `1.0000 / 0.5000` | `1.0000` | `15.21 / 16.95` |
| `rapid_successive_changes` (`3`, `2`) | `reval_selective` | `2` (`2/0/0`) | `1` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `25.03 / 28.30` |
| `large_graph_scale` (`250`, `18`, `.rl`) | `naive_retrieval` | `0` (`0/0/18`) | `232` | `0.0720` | `0.0000 / 0.0000` | `1.0000` | `16.37 / 22.34` |
| `large_graph_scale` (`250`, `18`, `.rl`) | `full_refresh` | `250` (`18/232/0`) | `0` | `0.0000` | `0.0720 / 1.0000` | `0.0000` | `12.28 / 17.10` |
| `large_graph_scale` (`250`, `18`, `.rl`) | `reval_selective` | `18` (`18/0/0`) | `232` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `140.25 / 164.89` |

Full machine-readable measurements (`relate-db==1.5.0`, Windows 11, Python 3.12.10, `repeats=5`) and complete timing/ground-truth methodology live at [`benchmarks/contextrotbench/results/v0.1.0.json`](benchmarks/contextrotbench/results/v0.1.0.json) and [`benchmarks/contextrotbench/METHODOLOGY.md`](benchmarks/contextrotbench/METHODOLOGY.md). Controlled `cProfile` statement instrumentation on `large_graph_scale` (separate from un-instrumented trial timings above) measured a Cypher optimization reduction from `199.03 ms` (`171` statements) to `145.46 ms` (`127` statements).

### Known limitations

- **Explicit dependency registration:** Selective propagation depends on registered `DEPENDS_ON` edges and optional `Evidence.section_hint` anchors. As shown in `incomplete_dependency_coverage` above (`0.5000` recall), unmodeled real-world dependencies produce false negatives; run `reval assurance` (`incomplete_dependency_coverage` links directly to `orphaned_context` diagnostics in the benchmark output) to surface missing structural coverage before relying on strict results.
- **Synthetic benchmark scope:** `ContextRotBench` measures deterministic local Relate graph traversal and strict retrieval gating; automated LLM extraction or network API latencies are not included.
- **Single-writer local model:** Each `.rl` workspace is owned by one `WorkspaceOwner` process (`workers=1`); `reval serve` binds `127.0.0.1` by default and refuses remote binding without `--allow-remote` and an explicit `--api-token` / `REVAL_API_TOKEN`.

## Where the data lives

The persistent single-file Relate database lives at [**`data/reval.rl`**](data/reval.rl).

| Workspace element | Seeded contents in `data/reval.rl` |
| --- | --- |
| **Sources (`4`)** | `auth-spec` (drifted `v1 -> v2`), `security-policy`, `legacy-gateway-cfg`, `billing-api` |
| **Claims (`7`)** | `3 verified`, `2 stale` (`ctx_auth_signing`, `ctx_token_validation`), `2 disputed` (`ctx_timeout_policy` vs `ctx_timeout_gateway`) |
| **Decisions (`2`)** | `dec_gateway_jwt` (`executed`, flagged `remediation_required`), `dec_billing_webhook_verifier` (`executed`, `verified`) |
| **Open repair tasks (`5`)** | Actionable revalidation, dispute, and remediation tasks linked via `FOR_TARGET` |

Query [`data/reval.rl`](data/reval.rl) directly in read-only mode from Python with `relate-db` (when no active `reval serve` process holds the write lock):

```python
import relate

conn = relate.connect("data/reval.rl", read_only=True)
rows = conn.execute(
    "MATCH (c:Claim) RETURN c.id AS id, c.status AS status, c.statement AS statement ORDER BY c.id"
).data()
for row in rows:
    print(row)
conn.close()
```

Regenerate [`data/reval.rl`](data/reval.rl) deterministically at any time:

```bash
reval seed --db data/reval.rl
```
