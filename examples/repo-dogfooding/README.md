# Reval Repository Dogfooding Example

This example uses Reval to govern architectural context derived from Reval's own repository files (`AGENTS.md`, `README.md`, `docs/product/vision.md`, `docs/architecture/overview.md`, and `pyproject.toml`) inside an isolated directory so canonical documentation and `data/reval.rl` stay untouched.

## 1. Initialize an isolated workspace

```bash
python examples/repo-dogfooding/init_workspace.py
```

This stages copies of the repository docs under `examples/repo-dogfooding/.reval/docs` and populates `examples/repo-dogfooding/.reval/repo_context.rl` (`workspace_id="reval-dogfooding"`).

## 2. Run the isolated requirement-drift walkthrough

```bash
python examples/repo-dogfooding/demo_drift.py
```

The script works strictly in a temporary directory, modifies a copied section of `AGENTS.md`, verifies granular section matching (`Architecture & Engineering Guardrails` invalidated while `Verification` stays preserved), cascades staleness through `WorkspaceOwner` and MCP assumptions while leaving `REFERENCES` citations intact, enforces strict blocking, repairs affected claims, and records explicit remediation for an executed architectural decision.

## 3. Connect an MCP coding assistant

Configurations included in this directory:

- **Claude Desktop / Cursor / generic MCP clients:** [mcp.json](mcp.json)
- **Gemini CLI:** [gemini-settings.json](gemini-settings.json)
- **OpenCode:** [opencode.json](opencode.json)

Pair your assistant configuration with [AGENT_CONTEXT_PROTOCOL.md](AGENT_CONTEXT_PROTOCOL.md) as optional coding-agent workflow instructions. *(Replace `reval` with `.venv/Scripts/reval.exe` or `.venv/bin/reval` when running from an unactivated virtual environment, or let `reval mcp` discover an active `reval serve` sidecar.)*

## 4. Evaluate a live assistant before & after drift

Run a guided Gemini CLI (`gemini-3.5-flash-lite`) before/after source-drift task evaluation inside a temporary staged copy using explicit `--read-only` MCP permissions and `--approval-mode plan` *(Note: invoking `gemini` sends prompts and read-only MCP tool responses to Google's external model endpoint)*:

```powershell
.\.venv\Scripts\python.exe examples\repo-dogfooding\eval_agent_task.py
```

Captured results from both the hardened `--read-only` rerun and the initial guided trial live in [AGENT_EVAL_REPORT.md](AGENT_EVAL_REPORT.md).
