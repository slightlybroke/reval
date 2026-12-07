"""Repeatable real coding-agent evaluation against isolated Reval MCP dogfooding workspace.

Supports executing Gemini CLI (`gemini -m gemini-3.5-flash-lite`) end-to-end before and after
isolated source drift, capturing real MCP tool calls, blocked context, evidence inspection,
and downstream decisions. Falls back cleanly with explicit diagnostic reporting if an
external LLM agent CLI is unavailable.
"""

from __future__ import annotations

import argparse
import json
import os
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
                ],
                "trust": True,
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


def _run_gemini_turn(
    workspace_dir: Path,
    *,
    prompt: str,
    model: str,
    timeout_s: int = 120,
) -> dict[str, Any]:
    env = os.environ.copy()
    env["GEMINI_CLI_TRUST_WORKSPACE"] = "true"
    cmd = [
        shutil.which("gemini.cmd") or shutil.which("gemini") or "gemini",
        "--skip-trust",
        "--approval-mode",
        "yolo",
        "-m",
        model,
        "--allowed-mcp-server-names",
        "reval",
        "-o",
        "json",
        "-p",
        prompt,
    ]
    t0 = time.perf_counter()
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
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    parsed = _extract_json_block(proc.stdout)
    return {
        "returncode": proc.returncode,
        "elapsed_ms": elapsed_ms,
        "parsed": parsed,
        "stderr_tail": proc.stderr[-1200:] if proc.stderr else "",
    }


def evaluate_gemini_before_after_drift(*, model: str = "gemini-3.5-flash-lite") -> dict[str, Any]:
    if not (shutil.which("gemini.cmd") or shutil.which("gemini")):
        raise RuntimeError("gemini CLI not found on PATH; cannot execute external autonomous agent evaluation.")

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
            "3) Call coverage_assurance to check workspace structural gaps. "
            "Reply concisely with the claim status, supporting source revision, any assurance gaps, and whether WorkspaceOwner context is ready to rely on."
        )
        before_res = _run_gemini_turn(ws_dir, prompt=pre_prompt, model=model)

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
        after_res = _run_gemini_turn(ws_dir, prompt=post_prompt, model=model)

        return {
            "agent_binary": shutil.which("gemini.cmd") or shutil.which("gemini"),
            "model": model,
            "before_drift": before_res,
            "sync_event": sync_out,
            "after_drift": after_res,
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate real external coding agent against Reval MCP.")
    parser.add_argument("--model", default="gemini-3.5-flash-lite", help="Gemini CLI model name.")
    parser.add_argument("--out", default=None, help="Optional JSON report output file path.")
    args = parser.parse_args(argv)
    report = evaluate_gemini_before_after_drift(model=args.model)
    payload = json.dumps(report, indent=2)
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
