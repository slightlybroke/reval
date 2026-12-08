"""Guided external coding-agent integration evaluation over Reval MCP.

External-provider egress disclosure:
Invoking this script sends prompts and read-only Reval context outputs to Google's
configured external Gemini model endpoint (`gemini-3.5-flash-lite` by default).
Local repository paths and credentials are redacted from captured trace outputs.

Configures the MCP server strictly with `--read-only`, runs Gemini CLI in read-only
`--approval-mode plan` without blanket `yolo` auto-approval, validates exit codes and
expected MCP tool calls in both pre-drift and post-drift phases, and exits non-zero if
any phase fails.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from init_workspace import DOGFOOD_WORKSPACE_ID, initialize_dogfooding_workspace

from reval import Reval
from reval.sentinel import sync_workspace_sources

PHASE_A_REQUIRED_TOOLS = frozenset(
    {
        "mcp_reval_retrieve_context",
        "mcp_reval_inspect_context",
        "mcp_reval_coverage_assurance",
    }
)
PHASE_C_REQUIRED_TOOLS = frozenset(
    {
        "mcp_reval_retrieve_context",
        "mcp_reval_check_context",
        "mcp_reval_analyze_impact",
        "mcp_reval_preview_repair",
    }
)


def _sanitize_trace_text(text: str, *, ws_dir: Path) -> str:
    cleaned = text.replace(str(ws_dir), "<WORKSPACE_TMP>")
    cleaned = cleaned.replace(str(ws_dir.resolve()), "<WORKSPACE_TMP>")
    home = str(Path.home())
    if home:
        cleaned = cleaned.replace(home, "<HOME>")
    # Redact common key/token patterns if surfaced in stderr/errors
    cleaned = re.sub(r"(AIza[0-9A-Za-z\-_]{10,}|sk-[0-9A-Za-z\-_]{10,})", "<REDACTED_TOKEN>", cleaned)
    return cleaned


def _sanitize_value(obj: Any, *, ws_dir: Path) -> Any:
    if isinstance(obj, str):
        return _sanitize_trace_text(obj, ws_dir=ws_dir)
    if isinstance(obj, list):
        return [_sanitize_value(x, ws_dir=ws_dir) for x in obj]
    if isinstance(obj, dict):
        return {k: _sanitize_value(v, ws_dir=ws_dir) for k, v in obj.items()}
    return obj


def _write_project_gemini_mcp(workspace_dir: Path, db_path: Path) -> Path:
    gemini_dir = workspace_dir / ".gemini"
    gemini_dir.mkdir(parents=True, exist_ok=True)
    cfg = {
        "mcpServers": {
            "reval": {
                "command": sys.executable,
                "args": [
                    "-m",
                    "reval.cli",
                    "mcp",
                    "--db",
                    str(db_path),
                    "--workspace",
                    DOGFOOD_WORKSPACE_ID,
                    "--standalone",
                    "--read-only",
                ],
            }
        }
    }
    cfg_path = gemini_dir / "settings.json"
    cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return cfg_path


def _extract_json_block(text: str) -> dict[str, Any]:
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return {"raw_output": text}
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return {"raw_output": text}


def _validate_phase_result(
    phase_name: str,
    result: dict[str, Any],
    *,
    required_tools: frozenset[str],
) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if result["returncode"] != 0:
        errors.append(f"{phase_name}: gemini exited with code {result['returncode']}")
    parsed = result.get("parsed") or {}
    if not isinstance(parsed, dict) or not parsed.get("response"):
        errors.append(f"{phase_name}: missing or empty assistant JSON 'response'")
    by_name = (((parsed.get("stats") or {}).get("tools") or {}).get("byName") or {})
    if not isinstance(by_name, dict):
        errors.append(f"{phase_name}: missing stats.tools.byName execution trace")
        return False, errors

    missing = [tool for tool in sorted(required_tools) if (by_name.get(tool) or {}).get("count", 0) < 1]
    if missing:
        errors.append(f"{phase_name}: expected MCP tools not called: {', '.join(missing)}")
    failed_tools = [tool for tool, info in by_name.items() if (info or {}).get("fail", 0) > 0]
    if failed_tools:
        errors.append(f"{phase_name}: MCP tool execution failures reported for {', '.join(failed_tools)}")
    return len(errors) == 0, errors


def _run_gemini_turn(
    workspace_dir: Path,
    *,
    prompt: str,
    model: str,
    required_tools: frozenset[str],
    timeout_s: int = 120,
) -> dict[str, Any]:
    gemini_bin = shutil.which("gemini.cmd") or shutil.which("gemini") or "gemini"
    env = os.environ.copy()
    # Trust only the isolated temporary workspace directory so headless CLI does not exit 55;
    # execution permissions remain constrained via --approval-mode plan, --allowed-tools, and --read-only MCP.
    env["GEMINI_CLI_TRUST_WORKSPACE"] = "true"
    cmd = [
        gemini_bin,
        "--skip-trust",
        "--approval-mode",
        "plan",
        "-m",
        model,
        "--allowed-mcp-server-names",
        "reval",
        "--allowed-tools",
        ",".join(sorted(required_tools)),
        "-o",
        "json",
        "-p",
        prompt,
    ]
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            cwd=workspace_dir,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
        )
        rc = proc.returncode
        stdout_text = proc.stdout or ""
        stderr_tail = proc.stderr[-1200:] if proc.stderr else ""
    except subprocess.TimeoutExpired as exc:
        rc = -1
        stdout_text = exc.stdout if isinstance(exc.stdout, str) else ""
        stderr_tail = f"Timed out after {timeout_s}s"

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    parsed = _extract_json_block(stdout_text)
    return _sanitize_value(
        {
            "returncode": rc,
            "elapsed_ms": elapsed_ms,
            "parsed": parsed,
            "stderr_tail": stderr_tail,
        },
        ws_dir=workspace_dir,
    )


def evaluate_gemini_before_after_drift(*, model: str = "gemini-3.5-flash-lite") -> dict[str, Any]:
    gemini_bin = shutil.which("gemini.cmd") or shutil.which("gemini")
    if not gemini_bin:
        raise RuntimeError("gemini CLI not found on PATH; cannot execute external assistant evaluation.")

    with tempfile.TemporaryDirectory() as tmp:
        ws_dir = Path(tmp) / "agent_ws"
        db_path = Path(tmp) / "repo_context.rl"
        initialize_dogfooding_workspace(db_path=db_path, workspace_dir=ws_dir)
        _write_project_gemini_mcp(ws_dir, db_path)

        pre_prompt = (
            "You are a coding assistant preparing an update to WorkspaceOwner. "
            "Use ONLY your `reval` MCP tools (do NOT edit files): "
            "1) Call retrieve_context with query='WorkspaceOwner' and policy='strict'. "
            "2) Call inspect_context with target_id='repo_single_owner' to verify its supporting source revision and dependencies. "
            "3) Call coverage_assurance to check workspace structural diagnostics. "
            "Reply concisely with the claim status, supporting source revision, any assurance diagnostics, and whether WorkspaceOwner context is ready to rely on."
        )
        before_res = _run_gemini_turn(
            ws_dir,
            prompt=pre_prompt,
            model=model,
            required_tools=PHASE_A_REQUIRED_TOOLS,
        )

        # Introduce requirement change in isolated workspace copy of AGENTS.md
        copied_agents = ws_dir / "AGENTS.md"
        orig = copied_agents.read_text(encoding="utf-8")
        updated = orig.replace(
            'persistent workspaces and `":memory:"` for isolated unit tests.',
            'persistent workspaces (now requiring WAL audit sidecar coordination) and `":memory:"` for isolated unit tests.',
        )
        if updated == orig:
            updated = orig + "\n\n## Architecture & Engineering Guardrails\nRequire WAL audit sidecar on .rl writes.\n"
        copied_agents.write_text(updated, encoding="utf-8")

        with Reval.open(db_path, workspace_id=DOGFOOD_WORKSPACE_ID) as rv:
            sync_out = [r.to_dict() for r in sync_workspace_sources(rv, workspace_root=ws_dir) if r.changed]

        post_prompt = (
            "A teammate modified project docs while your task was open. Before generating code, use ONLY your `reval` MCP tools: "
            "1) Call retrieve_context with query='WorkspaceOwner' and policy='strict'. "
            "2) Call check_context on target_id='repo_single_owner' and target_id='dec_arch_single_owner'. "
            "3) Call analyze_impact on source_id='agents-md' and preview_repair on claim_id='repo_single_owner'. "
            "4) Report what was blocked vs returned, why executed decision dec_arch_single_owner requires explicit remediation, "
            "and whether an agent may rely on the old WorkspaceOwner assumption right now."
        )
        after_res = _run_gemini_turn(
            ws_dir,
            prompt=post_prompt,
            model=model,
            required_tools=PHASE_C_REQUIRED_TOOLS,
        )

        ok_a, errs_a = _validate_phase_result("before_drift", before_res, required_tools=PHASE_A_REQUIRED_TOOLS)
        ok_c, errs_c = _validate_phase_result("after_drift", after_res, required_tools=PHASE_C_REQUIRED_TOOLS)
        all_errors = errs_a + errs_c

        return {
            "evaluation_mode": "guided_read_only_mcp_enforced",
            "model": model,
            "external_provider_egress": "Google Gemini API received prompts and read-only Reval MCP responses",
            "sync_event": _sanitize_value(sync_out, ws_dir=ws_dir),
            "before_drift": before_res,
            "after_drift": after_res,
            "validation_passed": ok_a and ok_c,
            "validation_errors": all_errors,
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate external Gemini CLI against read-only Reval MCP.")
    parser.add_argument("--model", default="gemini-3.5-flash-lite", help="Gemini CLI model name.")
    parser.add_argument("--out", default=None, help="Optional sanitized JSON report output file path.")
    args = parser.parse_args(argv)
    report = evaluate_gemini_before_after_drift(model=args.model)
    payload = json.dumps(report, indent=2)
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    print(payload)
    if not report["validation_passed"]:
        print("Evaluation validation failed:", "; ".join(report["validation_errors"]), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
