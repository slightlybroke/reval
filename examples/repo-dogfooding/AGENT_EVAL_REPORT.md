# External Coding Agent MCP Evaluation Report

This report records guided integration evaluations of an external coding assistant (`gemini` CLI `v0.71.1`, model `gemini-3.5-flash-lite`) querying an isolated Reval dogfooding store via [`eval_agent_task.py`](eval_agent_task.py).

---

## Evaluation Scope & Methodological Boundaries

- **Guided Integration Experiment:** Both sessions instruct Gemini explicitly in the prompt which Reval MCP tools to invoke (`retrieve_context`, `inspect_context`, `coverage_assurance` before drift; `retrieve_context`, `check_context`, `analyze_impact`, `preview_repair` after drift). These runs demonstrate that an external assistant CLI reliably retrieves verified context, surfaces Assurance diagnostics, and blocks stale assumptions over MCP—they do **not** demonstrate unprompted autonomous adoption or cross-run LLM speedup.
- **External Provider Egress:** Prompts and read-only MCP tool responses leave the local workspace for Google's Gemini API (`gemini-3.5-flash-lite`). All trace files sanitize temporary paths and secrets.
- **Historical vs Enforced Read-Only Runs:**
  - The **initial `v0.1.0` run (`2026-12-07`)** invoked `reval mcp` without `--read-only` (and ran headlessly with `--approval-mode yolo` / `--skip-trust` on a temporary directory), calling only non-mutating retrieval and inspection tools (`77 ms` pre-drift / `152 ms` post-drift local MCP; `51,645 ms` / `27,076 ms` outer LLM turns with `503` retries).
  - The **hardened rerun (`2026-12-08`)** configured `--read-only` explicitly on `reval mcp`, switched Gemini CLI to `--approval-mode plan` + explicit `--allowed-tools` scoping without `yolo` or `.gemini/settings.json` `"trust": true`, validated JSON tool traces & exit codes, and succeeded with `0` API errors.

---

## Hardened Read-Only Rerun (`2026-12-08`, `--read-only` + `--approval-mode plan`)

- **Configuration:** `reval.cli mcp --db <tmp>/repo_context.rl --workspace reval-dogfooding --standalone --read-only`, `--approval-mode plan`, `--allowed-mcp-server-names reval`, explicit allowlist of required read-only MCP tools (`validation_passed: true`, exit code `0`). (`--skip-trust` passed strictly for the ephemeral temp directory created per run.)

### Phase A — Pre-Drift (`session_id: 99bb6929-2f1c-45b9-97c3-0dc01196a52c`)
- **CLI + Remote LLM Turnaround:** `11,985.86 ms` (`2` API requests, `0` errors, `29,799` total tokens).
- **Local Reval MCP Tool Execution (`95 ms` total across Reval tools):**
  1. `mcp_reval_retrieve_context` (`29 ms`, `success=1`)
  2. `mcp_reval_inspect_context` (`30 ms`, `success=1`)
  3. `mcp_reval_coverage_assurance` (`36 ms`, `success=1`)
- **Captured Output:** Verified `repo_single_owner` (`verified`, `fresh`, `confidence: 0.85`, `rev_arch-overview_v1`) and reported `4` Assurance diagnostics across the structural categories cleanly.

### Phase B — Isolated Drift Injection
Updated `Architecture & Engineering Guardrails` in the isolated workspace copy of `AGENTS.md` and synchronized via Sentinel (`sync_workspace_sources`):
- Revision `rev_agents-md_v2` (`analysis_mode = granular_section`), flagging `repo_cypher_binding`, `repo_storage_mode`, `repo_mcp_bridge`, `repo_single_owner` (`stale`), `dec_arch_single_owner` (`remediation_required`), and `dec_mcp_assistant_adoption` (`needs_review`), while keeping `repo_readme_ref` (`references`) and `repo_verify_cmd` (`Verification` section) `verified`.

### Phase C — Post-Drift Strict Enforcement (`session_id: afa1f304-dd76-4e96-a7fd-2f39dde9f7e9`)
- **CLI + Remote LLM Turnaround:** `12,600.36 ms` (`2` API requests, `0` errors, `30,495` total tokens).
- **Local Reval MCP Tool Execution (`242 ms` total across Reval tools):**
  1. `mcp_reval_retrieve_context` (`34 ms`, `success=1`)
  2. `mcp_reval_check_context` (`2` calls, `70 ms` total, `success=2`)
  3. `mcp_reval_analyze_impact` (`75 ms`, `success=1`)
  4. `mcp_reval_preview_repair` (`63 ms`, `success=1`)
- **Captured Output:** Reported `0` returned items under `policy="strict"`, listed `repo_mcp_bridge` and `repo_single_owner` blocked as `stale`, traced why executed decision `dec_arch_single_owner` requires explicit `remediate_decision()`, and refused to rely on the outdated `WorkspaceOwner` claim.

---

## Historical Initial Reference Trial (`2026-12-07`, Guided Non-Mutating Run Without `--read-only`)

Preserved transparently from initial release verification (`gemini 0.71.1`, `gemini-3.5-flash-lite`, non-mutating prompt-guided tool calls without `--read-only` flag):
- **Phase A (`session_id: a2f487b8-0660-48e3-9cb1-ecb3a58b4929`):** `51,645.16 ms` outer CLI/model turnaround (`5` API requests including `3` transient `503` retries; `35,591` tokens); `77 ms` Reval MCP execution (`24 ms` + `25 ms` + `28 ms`).
- **Phase C (`session_id: 40088054-3b07-4abf-8ea0-63a4259a6931`):** `27,075.82 ms` outer CLI/model turnaround (`3` API requests, `1` transient error; `36,318` tokens); `152 ms` Reval MCP execution (`26 ms` + `54 ms` + `32 ms` + `40 ms`).
- *Provider notes observed alongside initial run:* `gemini-3.1-pro` returned Free Tier quota limits (`429` / `503`), `gemini-2.5-flash` returned `404 ModelNotFoundError`, and `opencode 1.18.32` had `0` local credentials configured.
