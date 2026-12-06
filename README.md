<img src="./logo.svg" alt="Reval" width="164" />

# Reval

The context integrity platform for AI agents — keeping persistent agent knowledge, evidence, dependencies, and decisions aligned as reality changes.

## Use case

AI agents running over weeks or months suffer from **context rot**: API specifications drift, policies contradict legacy configurations, supporting evidence changes, and executed decisions continue relying on invalidated assumptions. The most dangerous context is not obviously wrong—it is context that *used to be right*.

Reval acts as an embedded context integrity control plane rather than a passive memory archive. Instead of treating stored facts as isolated text chunks, Reval tracks **which relationships determine validity**:

- **Evidence & revision provenance** (`SUPPORTED_BY`, `DERIVED_FROM`, `HAS_REVISION`, `SUPERSEDES`, `CONTRADICTED_BY`): ties every claim back to immutable source revisions and preserves conflicting assertions as `disputed` instead of blindly trusting the newest write.
- **Typed dependency semantics** (`DEPENDS_ON` with `requires`, `derived_from`, `constrained_by`, `supports`, and `references`): propagates staleness across mandatory validity chains, falls back cleanly when independent `supports` remain verified, and keeps `references`-only citations unaffected to prevent excessive invalidation.
- **Decision attribution** (`USED_CONTEXT`): links agent decisions to the exact claims they relied upon, flagging executed or proposed decisions as `needs_review` without rewriting decision history.
- **Policy-gated retrieval & repair** (`TRIGGERED`, `AFFECTS`, `FOR_TARGET`): blocks `stale` or `disputed` claims under `strict` policy, annotates them with warnings under `advisory` policy, and tracks selective verification tasks until downstream context is reconciled.

## How it uses Relate

- **Mode:** `single file`
- **Why this mode:** Reval is local-first infrastructure designed to run directly alongside an agent without requiring an external database server. In-memory mode (`:memory:`) discards belief history, dependency edges, and repair audit trails on exit, so it is reserved exclusively for isolated unit tests. Directory mode spreads state across Parquet segments, write-ahead logs, and lock sidecars. Single-file mode (`.rl`) stores the entire workspace context graph in one self-contained, SQLite-style database artifact—making persistent workspaces trivial to inspect, back up, open safely in `read_only=True` mode, or transfer cleanly between agents and developer environments.
- **What the graph models:**
  - **Nodes:** `Workspace`, `Source`, `SourceRevision`, `Evidence`, `Claim`, `Decision`, `InvalidationEvent`, and `RepairTask`.
  - **Relationships:** `BELONGS_TO`, `HAS_REVISION`, `SUPERSEDES`, `SUPPORTED_BY`, `DERIVED_FROM`, `CONTRADICTED_BY`, `DEPENDS_ON` (carrying typed `semantics`), `USED_CONTEXT` (with `historical` lineage flags), `TRIGGERED`, `AFFECTS`, and `FOR_TARGET`.
  - **Cypher execution:** Parameterized Cypher queries (`$param`) enforce uniqueness constraints, detect claim contradictions across `(subject, predicate, environment)`, trace transitive blast-radius paths (`[:DEPENDS_ON*1..8]`), gate retrieval by lifecycle state (`verified`, `stale`, `disputed`, `superseded`), and reconcile repairs inside atomic transactions.

## Setup and run

### Prerequisites

- Python 3.11 or newer

### Install

```bash
python -m venv .venv
# Windows (PowerShell): .\.venv\Scripts\Activate.ps1
# macOS / Linux:        source .venv/bin/activate
pip install -e ".[dev]"
```

### Run against the workspace graph

Inspect overall workspace integrity, trace blast-radius impact from source drift, and compare `strict` vs `advisory` policy retrieval:

```bash
reval health
reval impact auth-spec
reval retrieve "authentication" --policy strict
reval retrieve "authentication" --policy advisory
reval inspect dec_gateway_jwt
```

You can also run the automated test suite or test live source updates and repairs on a temporary workspace file:

```bash
pytest
reval seed --db demo.rl
reval repair ctx_auth_signing --db demo.rl --source auth-spec --object RS256_JWKS --statement "Authentication service issues RS256 JWT tokens validated via JWKS." --note "Reconciled with auth-spec v2"
reval health --db demo.rl
```

## Where the data lives

The persistent single-file Relate store lives at [data/reval.rl](data/reval.rl).

It contains the `engineering` workspace graph—sources (`auth-spec`, `security-policy`, `legacy-gateway-cfg`, `billing-api`), immutable `SourceRevision` chains, `verified`, `stale`, and `disputed` claims, typed `DEPENDS_ON` edges (`derived_from`, `constrained_by`, `references`), `Decision` nodes, `InvalidationEvent` records, and open `RepairTask` entries.

You can query it directly in read-only mode from Python using `relate-db`:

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

To regenerate [data/reval.rl](data/reval.rl) deterministically at any time, run:

```bash
reval seed --db data/reval.rl
```
