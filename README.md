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
    <strong>Website:</strong> <a href="https://try-reval.vercel.app/">https://try-reval.vercel.app/</a> &nbsp;·&nbsp;
    <strong>Demo Video:</strong> <a href="https://youtu.be/Vp_JohfBRQ0">https://youtu.be/Vp_JohfBRQ0</a> &nbsp;·&nbsp;
    <strong>Devpost:</strong> <a href="https://devpost.com/software/reval-the-context-integrity-platform">Devpost</a> &nbsp;·&nbsp;
    <strong>Repository:</strong> <a href="https://github.com/slightlybroke/reval">https://github.com/slightlybroke/reval</a>
  </p>

  <p>
    <a href="#quickstart">Quickstart</a> &nbsp;·&nbsp;
    <a href="#use-case">Use case</a> &nbsp;·&nbsp;
    <a href="#how-it-uses-relate">How it uses Relate</a> &nbsp;·&nbsp;
    <a href="#setup-and-run">Setup and run</a> &nbsp;·&nbsp;
    <a href="#reval-studio">Reval Studio</a> &nbsp;·&nbsp;
    <a href="#mcp-server--sentinel">MCP &amp; Sentinel</a> &nbsp;·&nbsp;
    <a href="#architecture--benchmarks">Benchmarks</a> &nbsp;·&nbsp;
    <a href="#where-the-data-lives">Where the data lives</a>
  </p>
</div>

---

## Quickstart

1. **Explore the public browser walkthrough & demo:** Visit [https://try-reval.vercel.app/](https://try-reval.vercel.app/) *(client-side simulation with zero writable backend)*, watch the [demo video](https://youtu.be/Vp_JohfBRQ0), or view the [Devpost showcase](https://devpost.com/software/reval-the-context-integrity-platform).
2. **Run the deterministic coding-agent example (temporary local `.rl` store):**
   ```powershell
   git clone https://github.com/slightlybroke/reval.git
   cd reval
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -e ".[all]"
   .\.venv\Scripts\python.exe examples\coding-agent\demo.py
   ```
3. **Launch local Reval Studio on `http://127.0.0.1:8787`:**
   ```powershell
   .\.venv\Scripts\reval.exe serve --db data\reval.rl --port 8787
   ```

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
- **Why this mode:** Reval is local-first infrastructure built to run alongside an agent without an external database server. Choosing **single-file (`.rl`)** mode lets Relate provide the persistent graph representation and parameterized Cypher storage (`Source`, `SourceRevision`, `Evidence`, `Claim`, typed `DEPENDS_ON`, `Decision`, and `RepairTask` records) in one portable artifact that opens safely in `read_only=True` inspection mode when idle. Reval layers a dedicated database owner thread—**`WorkspaceOwner (Dedicated Database Owner Thread)`**—on top to serialize workspace reads and writes through a FIFO queue for Relate's thread-affine connections (`threadsafety = 1`), supporting both active server IPC coordination (`reval serve`) and `--standalone` client sessions.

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

- Python `>=3.11` declared in `pyproject.toml` *(verified end-to-end on Windows 11 with **Python `3.12.10`**; Python `3.11` has not been independently verified on this host)*.
- Node.js `20+` *(optional — only needed when rebuilding Studio UI sources; compiled Studio assets are packaged inside `reval-engine`)*.

### 1. Install

> **Distribution status (`v0.1.0`):** Reval `v0.1.0` is currently distributed from source (`https://github.com/slightlybroke/reval`). PyPI publication is planned *(detailed package registry verification notes live in [`docs/releases/v0.1.0.md`](docs/releases/v0.1.0.md))*. Clone the default `main` branch below; once remote tag `v0.1.0` is pushed, `git clone --branch v0.1.0 ...` can target the release tag specifically.

**Windows PowerShell (tested; uses explicit `.venv` executable paths without relying on shell activation):**

```powershell
git clone https://github.com/slightlybroke/reval.git
cd reval
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[all]"
```

**macOS / Linux (Unix shell equivalent; unexecuted on Windows host):**

```bash
git clone https://github.com/slightlybroke/reval.git
cd reval
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[all]"
```

For development and running tests:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\pytest.exe -v
```

*(Modular extras are also available: `pip install -e ".[api]"`, `".[sentinel]"`, or `".[mcp]"`.)*

### 2. Inspect the workspace, blast radius, and retrieval policies

Run against the pre-populated single-file Relate graph at [`data/reval.rl`](data/reval.rl):

```powershell
.\.venv\Scripts\reval.exe health
.\.venv\Scripts\reval.exe discover ./docs --preview
.\.venv\Scripts\reval.exe assurance
.\.venv\Scripts\reval.exe impact auth-spec
.\.venv\Scripts\reval.exe repair ctx_auth_signing --preview
.\.venv\Scripts\reval.exe retrieve "authentication" --policy strict
.\.venv\Scripts\reval.exe retrieve "authentication" --policy advisory
.\.venv\Scripts\reval.exe retrieve "authentication" --policy historical --as-of 2026-11-15T00:00:00Z --historical-mode known_at
.\.venv\Scripts\reval.exe inspect dec_gateway_jwt
```

### 3. Run the examples

[`examples/coding-agent/demo.py`](examples/coding-agent/demo.py) runs a deterministic walkthrough in a temporary workspace (starting in verified pre-drift state, blocking stale claims on disk drift while sparing `references`, repairing claims via `SUPERSEDES`, and recording a clearly labeled simulated operator remediation). [`examples/coding-agent/recording_workspace.py`](examples/coding-agent/recording_workspace.py) creates a repeatable persistent pre-drift workspace under `.reval/recording-workspace/recording.rl`:

```powershell
.\.venv\Scripts\python.exe examples\coding-agent\demo.py
.\.venv\Scripts\python.exe examples\coding-agent\recording_workspace.py --reset
```

[`examples/repo-dogfooding/README.md`](examples/repo-dogfooding/README.md) applies Reval to repository documentation cleanly inside an isolated workspace (`init_workspace.py`, `demo_drift.py`, and guided Gemini CLI evaluation [`AGENT_EVAL_REPORT.md`](examples/repo-dogfooding/AGENT_EVAL_REPORT.md)):

```powershell
.\.venv\Scripts\python.exe examples\repo-dogfooding\init_workspace.py
.\.venv\Scripts\python.exe examples\repo-dogfooding\demo_drift.py
```

### 4. Launch Reval Studio

Start the single-owner FastAPI control plane and compiled Studio UI on `http://127.0.0.1:8787`:

```powershell
.\.venv\Scripts\reval.exe serve --db data\reval.rl --port 8787
```

Optionally monitor local documentation directories simultaneously inside the dedicated owner process:

```powershell
.\.venv\Scripts\reval.exe serve --db data\reval.rl --port 8787 --watch ./docs
```

## Reval Studio

Reval Studio ships pre-compiled inside `reval-engine` (no runtime Node.js required) and provides **Overview**, **Discover** (staged candidate review from files and revisions), **Assurance** (eight structural diagnostic categories; observed gap counts depend on the workspace), **Graph Explorer**, **Context Registry**, **Sources** (with immutable `SUPERSEDES` revision history inspection), **Repairs & Disputes** (with diff + downstream blast-radius previews), **Policy Simulator**, and **Activity** views backed live by Relate.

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

*(A standalone static product website with an interactive client-side simulation is hosted at [https://try-reval.vercel.app/](https://try-reval.vercel.app/) and maintained under [`apps/web/`](apps/web/).)*

## MCP Server & Sentinel

### Sentinel & Security Boundaries

Ingest local files, reconcile workspace revisions, or run a debounced watcher (`reval watch` excludes `.git`, `.venv`, `node_modules`, symlink escapes outside workspace root, `.rl` database files, `.env*`, keys/certificates, and `.revalignore` patterns). Note that secret-path exclusions do **not** guarantee that ordinary Markdown or YAML files contain no sensitive strings, and optional AI extraction (`--ai` + `REVAL_ALLOW_EXTERNAL_LLM=1`, disabled by default) uses randomized prompt delimiters as defense-in-depth plus source-grounding and confidence caps (`<= 0.65`) without guaranteeing semantic correctness, human identity verification, or immunity to adversarial source text:

```powershell
.\.venv\Scripts\reval.exe source-add my-spec ./docs/spec.md --db demo.rl
.\.venv\Scripts\reval.exe sync --db demo.rl
.\.venv\Scripts\reval.exe watch ./docs --db demo.rl
```

When connecting to an authenticated remote `reval serve` instance, pass `--api-token` or set `REVAL_API_TOKEN`.

### MCP stdio integration

Reval registers **15 `@server.tool` endpoints** over stdio (`stderr` logging only, zero arbitrary Cypher execution): **8 read-only / inspection tools** (`context_health`, `retrieve_context`, `inspect_context`, `check_context`, `analyze_impact`, `coverage_assurance`, `list_candidates`, `preview_repair`) and **7 mutating tools** (`remember_context`, `record_decision`, `report_change`, `request_revalidation`, `repair_context`, `resolve_dispute`, `remediate_decision`) disabled when `--read-only` is passed:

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

Use `--read-only` to enforce read-only MCP access, `--standalone` to open the `.rl` file directly when no server owns it, or let `reval mcp` bridge via sidecar discovery to an active `WorkspaceOwner` server. Assistant templates (`mcp.json`, `gemini-settings.json`, `opencode.json`), protocol notes, the corrected guided `--read-only` Gemini CLI rerun, and initial reference trace live in [`examples/repo-dogfooding/AGENT_CONTEXT_PROTOCOL.md`](examples/repo-dogfooding/AGENT_CONTEXT_PROTOCOL.md) and [`examples/repo-dogfooding/AGENT_EVAL_REPORT.md`](examples/repo-dogfooding/AGENT_EVAL_REPORT.md).

## Architecture & Benchmarks

Detailed design notes live in [`docs/architecture/overview.md`](docs/architecture/overview.md).

Run [`benchmarks/contextrotbench/run_benchmark.py`](benchmarks/contextrotbench/run_benchmark.py) across all 10 scenarios (`large_graph_scale` tests 50 sources × 5 claims = 250 claims in `.rl` storage with 18 ground-truth affected claims across `lg_{0..5}_root`, `lg_{0..5}_d2`, and `lg_{0..5}_d4`):

```powershell
.\.venv\Scripts\python.exe benchmarks\contextrotbench\run_benchmark.py --repeats 5
```

Canonical corrected 5-repeat measurements (isolated post-drift workspaces, deterministic consistency verified across all 5 repeats; preserves original [`v0.1.0.json`](benchmarks/contextrotbench/results/v0.1.0.json) untouched alongside [`v0.1.0-corrected.json`](benchmarks/contextrotbench/results/v0.1.0-corrected.json)):

| Scenario (`claims`, `gt`) | Strategy | Flagged (`tp/fp/fn`) | Safe returned (`preserved_safe`) | Stale exposure (rate) | Precision / Recall | Context avail. | Median / Max (`p95`) ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `linear_chains` (`16`, `3`) | `naive_retrieval` | `0` (`0/0/3`) | `13` | `0.1875` | `0.0000 / 0.0000` | `1.0000` | `1.89 / 3.72` |
| `linear_chains` (`16`, `3`) | `full_refresh` | `16` (`3/13/0`) | `0` | `0.0000` | `0.1875 / 1.0000` | `0.0000` | `1.20 / 2.40` |
| `linear_chains` (`16`, `3`) | `reval_selective` | `3` (`3/0/0`) | `13` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `13.68 / 41.88` |
| `diamond_dependencies` (`6`, `4`) | `reval_selective` | `4` (`4/0/0`) | `2` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `25.58 / 29.77` |
| `cyclic_graphs` (`4`, `3`) | `reval_selective` | `3` (`3/0/0`) | `1` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `18.97 / 22.77` |
| `independent_supports` (`5`, `2`) | `reval_selective` | `2` (`2/0/0`) | `3` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `21.05 / 22.38` |
| `non_propagating_references` (`4`, `2`) | `reval_selective` | `2` (`2/0/0`) | `2` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `14.38 / 15.02` |
| `disputed_claims` (`3`, `2`) | `naive_retrieval` | `0` (`0/0/2`) | `1` | `0.6667` | `0.0000 / 0.0000` | `1.0000` | `1.43 / 1.56` |
| `disputed_claims` (`3`, `2`) | `reval_selective` | `2` (`2/0/0`) | `1` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `11.46 / 13.26` |
| `missing_deleted_sources` (`3`, `2`) | `reval_selective` | `2` (`2/0/0`) | `1` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `12.71 / 15.08` |
| `incomplete_dependency_coverage` (`3`, `2`) | `reval_selective` | `1` (`1/0/1`) | `1` | `0.5000` | `1.0000 / 0.5000` | `1.0000` | `12.21 / 13.30` |
| `rapid_successive_changes` (`3`, `2`) | `reval_selective` | `2` (`2/0/0`) | `1` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `24.13 / 27.88` |
| `large_graph_scale` (`250`, `18`, `.rl`) | `naive_retrieval` | `0` (`0/0/18`) | `232` | `0.0720` | `0.0000 / 0.0000` | `1.0000` | `28.62 / 29.17` |
| `large_graph_scale` (`250`, `18`, `.rl`) | `full_refresh` | `250` (`18/232/0`) | `0` | `0.0000` | `0.0720 / 1.0000` | `0.0000` | `21.80 / 24.65` |
| `large_graph_scale` (`250`, `18`, `.rl`) | `reval_selective` | `18` (`18/0/0`) | `232` | `0.0000` | `1.0000 / 1.0000` | `1.0000` | `217.76 / 222.77` |

Complete timing boundaries, distinct workload disclosures, denominator formulas, `p95 = max of 5 samples` caveat, and per-trial millisecond arrays live in [`benchmarks/contextrotbench/results/v0.1.0-corrected.json`](benchmarks/contextrotbench/results/v0.1.0-corrected.json) and [`benchmarks/contextrotbench/METHODOLOGY.md`](benchmarks/contextrotbench/METHODOLOGY.md). Notice full refresh flags `232` unaffected claims for unnecessary review without performing full re-extraction/repair; Reval demonstrates **92.8% review-scope reduction** (`18` flagged vs `250`), not lower microbenchmark execution time against an unfiltered scan.

### Known limitations

- **Unmodeled dependency blind spots:** Selective propagation requires explicit `DEPENDS_ON` relationships. In `incomplete_dependency_coverage` (`0.5000` recall), omitting a dependency edge misses invalidation; `reval assurance` flags observable `orphaned_context` signs but cannot guarantee discovery of unmodeled real-world coupling.
- **Deterministic core scope:** Benchmarks measure local deterministic Relate execution without remote LLM latency.
- **Single-writer local model:** `WorkspaceOwner (Dedicated Database Owner Thread)` serializes writes on one process per `.rl` store (`workers=1`); `reval serve` binds `127.0.0.1` by default and refuses remote binding without `--allow-remote` and `--api-token` / `REVAL_API_TOKEN`.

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
