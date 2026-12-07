"""Integration tests for Reval MCP server over real stdio transport."""

from __future__ import annotations

import asyncio
import json
import sys
import threading
import time
from pathlib import Path

import uvicorn
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from reval.api import create_app
from reval.owner import RemoteWorkspaceClient
from reval.seed import seed_demo_workspace


async def _exercise_mcp_stdio(args: list[str]) -> tuple[list[str], dict[str, object], dict[str, object], bool]:
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "reval.cli", *args],
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools_res = await session.list_tools()
            tool_names = sorted(t.name for t in tools_res.tools)

            health_res = await session.call_tool("context_health", {})
            health_payload = json.loads(health_res.content[0].text)

            ret_res = await session.call_tool(
                "retrieve_context",
                {"query": "authentication", "policy": "strict"},
            )
            ret_payload = json.loads(ret_res.content[0].text)

            mut_res = await session.call_tool(
                "request_revalidation",
                {"claim_id": "ctx_billing_webhook", "reason": "MCP permission test"},
            )
            mut_is_error = bool(mut_res.is_error)
            return tool_names, health_payload, ret_payload, mut_is_error


def test_mcp_stdio_standalone_and_readonly(tmp_path: Path) -> None:
    db_file = tmp_path / "mcp_test.rl"
    seed_demo_workspace(db_file)

    # Read-only MCP mode exposes expected tools, blocks arbitrary Cypher, and rejects mutations
    tool_names, health, retrieved, mut_err = asyncio.run(
        _exercise_mcp_stdio(["mcp", "--db", str(db_file), "--standalone", "--read-only"])
    )
    assert "execute_cypher" not in tool_names
    assert {
        "context_health",
        "retrieve_context",
        "inspect_context",
        "check_context",
        "analyze_impact",
        "remember_context",
        "record_decision",
        "report_change",
        "request_revalidation",
        "repair_context",
        "resolve_dispute",
        "remediate_decision",
    } <= set(tool_names)
    assert health["total_claims"] == 7
    assert len(retrieved["blocked"]) == 1
    assert mut_err is True

    # Writable standalone mode allows mutations
    _, _, _, writable_err = asyncio.run(
        _exercise_mcp_stdio(["mcp", "--db", str(db_file), "--standalone"])
    )
    assert writable_err is False


def test_mcp_stdio_connected_to_live_server(tmp_path: Path) -> None:
    db_file = tmp_path / "mcp_srv.rl"
    seed_demo_workspace(db_file)
    port = 18790

    app = create_app(db_file, host="127.0.0.1", port=port, write_discovery_sidecar=True)
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        rc = RemoteWorkspaceClient(f"http://127.0.0.1:{port}")
        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            try:
                if rc.health()["total_claims"] == 7:
                    break
            except Exception:
                time.sleep(0.1)

        # Connects automatically via active server discovery without hitting Relate storage lock
        tool_names, health, _, mut_err = asyncio.run(
            _exercise_mcp_stdio(["mcp", "--db", str(db_file)])
        )
        assert "context_health" in tool_names
        assert health["total_claims"] == 7
        assert mut_err is False
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)
