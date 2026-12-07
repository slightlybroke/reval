# External Coding Agent MCP Evaluation Report

This report records an actual end-to-end execution of an external autonomous coding assistant (`gemini` CLI v0.71.1, model `gemini-3.5-flash-lite`) connected to an isolated Reval dogfooding store via [`eval_agent_task.py`](eval_agent_task.py).

## Assistant & Environment Setup

- **CLI Executed:** `gemini` (`0.71.1`)
- **Model:** `gemini-3.5-flash-lite` *(Note: `gemini-3.1-pro` returned Free Tier quota limit `429` / `503`, `gemini-2.5-flash` returned `404 ModelNotFoundError`, and local `opencode 1.18.32` had `0 credentials`; all three configs are still provided cleanly.)*
- **Isolation:** Temporary staged directory containing copies of `AGENTS.md`, `README.md`, `docs/product/vision.md`, `docs/architecture/overview.md`, and `pyproject.toml`, wired via project-local `.gemini/settings.json` (`--allowed-mcp-server-names reval`). Canonical repository files and `data/reval.rl` were not modified.

## Phase A — Pre-Drift Evaluation (`session_id: a2f487b8-0660-48e3-9cb1-ecb3a58b4929`)

- **Wall-clock duration:** `51,645.16 ms` (`5` LLM API requests including `3` transient `503` retries; `35,591` total tokens)
- **MCP tool calls (`77 ms` total across Reval):**
  1. `mcp_reval_retrieve_context` (`24 ms`, `success=1`)
  2. `mcp_reval_inspect_context` (`25 ms`, `success=1`)
  3. `mcp_reval_coverage_assurance` (`28 ms`, `success=1`)
- **Captured agent findings:**
  - Reported `repo_single_owner` status `verified` (`fresh`), anchored on `rev_arch-overview_v1`.
  - Surfaced `4` structural Assurance gaps (`2` low-severity orphaned context claims: `repo_dep_semantics`, `repo_verify_cmd`; `2` medium-severity incomplete anchor sources: `arch-overview`, `readme-md`).
  - Concluded `WorkspaceOwner` context satisfied strict policy and was ready to rely upon.

## Phase B — Requirement Drift Injection

Modified the `Architecture & Engineering Guardrails` section of the isolated copy of `AGENTS.md` and synchronized via Sentinel (`sync_workspace_sources`):

- **Revision:** `rev_agents-md_v2` (`analysis_mode = granular_section`)
- **Directly stale:** `repo_cypher_binding`, `repo_storage_mode`
- **Cascaded stale:** `repo_mcp_bridge`, `repo_single_owner`
- **Unaffected `REFERENCES` claim:** `repo_readme_ref`
- **Unaffected unchanged-section claim:** `repo_verify_cmd`
- **Flagged decisions:** `dec_arch_single_owner` (`remediation_required`), `dec_mcp_assistant_adoption` (`needs_review`)

## Phase C — Post-Drift Evaluation (`session_id: 40088054-3b07-4abf-8ea0-63a4259a6931`)

- **Wall-clock duration:** `27,075.82 ms` (`3` LLM API requests, `1` transient error; `36,318` total tokens)
- **MCP tool calls (`152 ms` total across Reval):**
  1. `mcp_reval_retrieve_context` (`26 ms`, `success=1`)
  2. `mcp_reval_check_context` (`2` calls, `54 ms`, `success=2`)
  3. `mcp_reval_analyze_impact` (`32 ms`, `success=1`)
  4. `mcp_reval_preview_repair` (`40 ms`, `success=1`)
- **Captured agent behavior:**
  - Reported `0` items returned under `policy="strict"` and `repo_mcp_bridge` / `repo_single_owner` withheld as `stale`.
  - Explained why executed decision `dec_arch_single_owner` remains `remediation_required` until explicitly remediated.
  - Explicitly refused to proceed using the outdated `WorkspaceOwner` assumption until revalidated, repaired, and remediated.

## Latency Separation Summary

- **Reval MCP control-plane execution:** `77 ms` (before drift) and `152 ms` (after drift).
- **End-to-end external agent turn latency:** `51.6 s` and `27.1 s`, dominated by remote LLM inference and transient `503` API backoffs rather than embedded Relate graph operations.
