<div align="center">
  <a href="#use-case">
    <img src="./assets/brand/banner.svg" alt="reval. - The Context Integrity Platform" width="100%" />
  </a>

  <p>
    <img src="https://img.shields.io/badge/Relate-Single--File%20(.rl)-55E6A5?style=flat-square&labelColor=0B1210" alt="Relate Single-File" />
    <img src="https://img.shields.io/badge/Python-3.11%2B-1E352D?style=flat-square&labelColor=0B1210" alt="Python 3.11+" />
    <img src="https://img.shields.io/badge/Cypher-Parameterized-1E352D?style=flat-square&labelColor=0B1210" alt="Parameterized Cypher" />
    <img src="https://img.shields.io/badge/License-Apache--2.0-1E352D?style=flat-square&labelColor=0B1210" alt="Apache-2.0 License" />
  </p>

  <p>
    <strong>Context integrity infrastructure for AI agents</strong> - keep persistent knowledge, evidence, dependencies, and decisions aligned as reality changes.
  </p>

  <p>
    <a href="#use-case">Use case</a> &nbsp;·&nbsp;
    <a href="#how-it-uses-relate">How it uses Relate</a> &nbsp;·&nbsp;
    <a href="#setup-and-run">Setup and run</a> &nbsp;·&nbsp;
    <a href="#where-the-data-lives">Where the data lives</a>
  </p>
</div>

---

## Use case

> *"The most dangerous context is not obviously wrong-it is context that used to be right."*

Long-running AI agents suffer from **context rot**: API specs drift, policies contradict legacy configs, supporting evidence goes stale, and executed decisions remain tethered to invalidated assumptions. Reval acts as an **embedded context integrity control plane** rather than a passive memory archive.

```mermaid
flowchart LR
    S["Source: auth-spec (v1 -> v2)"] -->|HAS_REVISION / SUPERSEDES| R["SourceRevision v2"]
    C1["Claim: ctx_auth_signing (STALE)"] -->|SUPPORTED_BY| R
    C2["Claim: ctx_token_validation (STALE)"] -->|"DEPENDS_ON (derived_from)"| C1
    C3["Claim: ctx_onboarding_ref (VERIFIED)"] -.->|"DEPENDS_ON (references)"| C1
    D["Decision: dec_gateway_jwt (NEEDS_REVIEW)"] -->|USED_CONTEXT| C2
```

Instead of treating stored facts as isolated strings, Reval models **which relationships determine validity**:

| Relationship | Semantics | Integrity behavior |
| --- | --- | --- |
| `SUPPORTED_BY` · `DERIVED_FROM` | Claim → Evidence → `SourceRevision` | Updating a source supersedes its active revision, marks directly supported claims `stale`, and opens a `RepairTask` |
| `DEPENDS_ON` (`requires`, `derived_from`, `constrained_by`) | Mandatory validity chain | Propagates staleness transitively across downstream claims |
| `DEPENDS_ON` (`supports`) | Alternative evidence support | Invalidates only if no independent `verified` support remains |
| `DEPENDS_ON` (`references`) | Informational citation | Recorded in impact paths **without** triggering invalidation |
| `CONTRADICTED_BY` | Conflicting `(subject, predicate, scope)` claims | Preserves both assertions and marks both `disputed` for review |
| `USED_CONTEXT` | `Decision` → `Claim` | Flags downstream decisions as `needs_review` without rewriting executed history |

## How it uses Relate

- **Mode:** `single file`
- **Why this mode:** Reval is local-first infrastructure built to run directly inside an agent process without an external database server. Choosing **single-file (`.rl`)** mode gives each workspace one self-contained, SQLite-style graph artifact that persists full provenance, dependency edges, and repair history on disk while staying trivial to copy, inspect, hand off between workflows, and open in `read_only=True` mode.

| Relate mode | Storage behavior | Role in Reval |
| --- | --- | --- |
| **In memory** (`:memory:`) | Volatile RAM graph discarded when closed | Used exclusively for isolated `pytest` runs |
| **Directory** | Splits state across Parquet segments, WAL logs, and lock sidecars | Not used - fragments portable workspace handoffs across directories |
| **Single file** (`.rl`) | One self-contained embedded graph file with zero daemon | **Primary workspace mode** - durable, portable, and safely inspectable read-only |

- **What the graph models:**
  - **Nodes:** `Workspace`, `Source`, `SourceRevision`, `Evidence`, `Claim`, `Decision`, `InvalidationEvent`, and `RepairTask`.
  - **Relationships:** `BELONGS_TO`, `HAS_REVISION`, `SUPERSEDES`, `SUPPORTED_BY`, `DERIVED_FROM`, `CONTRADICTED_BY`, `DEPENDS_ON` (carrying typed `semantics`), `USED_CONTEXT` (preserving `historical` lineage), `TRIGGERED`, `AFFECTS`, and `FOR_TARGET`.
  - **Cypher execution:** Parameterized Cypher (`$param`) enforces uniqueness constraints, detects contradictions across `(subject, predicate, environment)`, traverses transitive blast-radius paths (`[:DEPENDS_ON*1..8]`), gates retrieval under `strict` vs `advisory` policies, and reconciles repairs inside atomic transactions.

## Setup and run

### Prerequisites

- Python `3.11+`

### 1. Install

```bash
python -m venv .venv
# Windows (PowerShell): .\.venv\Scripts\Activate.ps1
# macOS / Linux:        source .venv/bin/activate
pip install -e ".[dev]"
```

### 2. Inspect workspace health, blast radius, and policy gating

Run against the pre-populated single-file Relate graph at [`data/reval.rl`](data/reval.rl):

```bash
reval health
reval impact auth-spec
reval retrieve "authentication" --policy strict
reval retrieve "authentication" --policy advisory
reval inspect dec_gateway_jwt
```

<details>
<summary>Sample CLI output from the persistent workspace store</summary>

```text
$ reval health
Workspace: engineering (data\reval.rl)
Sources:   4
Claims:    7 {'stale': 2, 'verified': 3, 'disputed': 2}
Repairs:   5 open
Decisions: 1/2 need review

$ reval impact auth-spec
Impact for source 'auth-spec' (active rev: rev_auth-spec_v2)
Affected claims:
  - ctx_token_validation [stale] (needs_revalidation) path=auth-spec -> ctx_token_validation
  - ctx_auth_signing [stale] (needs_revalidation) path=auth-spec -> ctx_auth_signing
Affected decisions:
  - dec_gateway_jwt [needs_review] (needs_review) path=auth-spec -> ctx_token_validation -> dec_gateway_jwt
Unaffected references:
  - ctx_onboarding_ref [verified] (unaffected_reference) path=auth-spec -> ctx_auth_signing -> ctx_onboarding_ref

$ reval retrieve "authentication" --policy strict
Query: 'authentication' | Policy: strict
Returned (1):
  + ctx_onboarding_ref [verified] Developer onboarding guide links to the authentication architecture overview.
Blocked (1):
  x ctx_auth_signing [stale] Supporting source 'auth-spec' updated to rev_auth-spec_v2
```

</details>

### 3. Run tests and live repair

```bash
pytest
reval seed --db demo.rl
reval repair ctx_auth_signing --db demo.rl --source auth-spec --object RS256_JWKS --statement "Authentication service issues RS256 JWT tokens validated via JWKS." --note "Reconciled with auth-spec v2"
reval health --db demo.rl
```

## Where the data lives

The persistent single-file Relate database lives at [**`data/reval.rl`**](data/reval.rl).

| Workspace element | Seeded contents in `data/reval.rl` |
| --- | --- |
| **Sources (`4`)** | `auth-spec` (drifted `v1 -> v2`), `security-policy`, `legacy-gateway-cfg`, `billing-api` |
| **Claims (`7`)** | `3 verified`, `2 stale` (`ctx_auth_signing`, `ctx_token_validation`), `2 disputed` (`ctx_timeout_policy` vs `ctx_timeout_gateway`) |
| **Decisions (`2`)** | `dec_gateway_jwt` (`executed`, flagged `needs_review`), `dec_billing_webhook_verifier` (`executed`, `verified`) |
| **Open repair tasks (`5`)** | Actionable revalidation and conflict-resolution items linked via `FOR_TARGET` |

Query [`data/reval.rl`](data/reval.rl) directly in read-only mode from Python with `relate-db`:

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
