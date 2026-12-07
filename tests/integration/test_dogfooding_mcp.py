"""Integration verification for isolated repository dogfooding and MCP stdio protocol."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import anyio
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

REPO_ROOT = Path(__file__).resolve().parents[2]
DOGFOOD_DIR = REPO_ROOT / "examples" / "repo-dogfooding"


def _load_module(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_dogfooding_drift_demo_isolated_and_non_destructive() -> None:
    agents_before = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    mod = _load_module("reval_dogfood_demo_test", DOGFOOD_DIR / "demo_drift.py")
    summary = mod.run_dogfooding_demo()

    assert summary["analysis_mode"] == "granular_section"
    assert set(summary["directly_stale"]) == {"repo_cypher_binding", "repo_storage_mode"}
    assert set(summary["cascaded_stale"]) == {"repo_mcp_bridge", "repo_single_owner"}
    assert summary["preserved_source"] == ["repo_verify_cmd"]
    assert summary["preserved_refs"] == ["repo_readme_ref"]
    assert summary["remediated_decision"] == "dec_arch_single_owner"
    assert set(summary["strict_after_repair"]) == {"repo_mcp_bridge_v2", "repo_single_owner_v2"}
    assert (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8") == agents_before


def test_dogfooding_mcp_json_and_live_stdio_session(tmp_path: Path) -> None:
    init_mod = _load_module("reval_dogfood_init_test", DOGFOOD_DIR / "init_workspace.py")
    mcp_cfg = json.loads((DOGFOOD_DIR / "mcp.json").read_text(encoding="utf-8"))
    assert "reval" in mcp_cfg["mcpServers"]
    assert "reval-readonly" in mcp_cfg["mcpServers"]
    assert "mcp" in mcp_cfg["mcpServers"]["reval"]["args"]
    assert "--read-only" in mcp_cfg["mcpServers"]["reval-readonly"]["args"]
    assert (DOGFOOD_DIR / "AGENT_CONTEXT_PROTOCOL.md").is_file()

    db_file = tmp_path / "dogfood_mcp.rl"
    docs_dir = tmp_path / "docs_copy"
    init_mod.initialize_dogfooding_workspace(db_path=db_file, workspace_dir=docs_dir)

    async def _run_stdio() -> None:
        ro_params = StdioServerParameters(
            command=sys.executable,
            args=[
                "-m",
                "reval.cli",
                "mcp",
                "--db",
                str(db_file),
                "--workspace",
                init_mod.DOGFOOD_WORKSPACE_ID,
                "--read-only",
                "--standalone",
            ],
        )
        async with stdio_client(ro_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = {t.name for t in (await session.list_tools()).tools}
                assert {
                    "retrieve_context",
                    "inspect_context",
                    "check_context",
                    "analyze_impact",
                    "report_change",
                    "repair_context",
                    "remediate_decision",
                    "coverage_assurance",
                    "list_candidates",
                    "preview_repair",
                } <= tools

                assure = await session.call_tool("coverage_assurance", {})
                assert assure.is_error is False
                assert assure.structured_content is not None
                assert len(assure.structured_content["gaps"]) >= 1
                assert sum(assure.structured_content["gaps_by_category"].values()) >= 1

                cands = await session.call_tool("list_candidates", {"status": "pending"})
                assert cands.is_error is False
                assert cands.structured_content is not None
                assert isinstance(cands.structured_content["items"], list)

                preview_ro = await session.call_tool("preview_repair", {"claim_id": "repo_mcp_bridge"})
                assert preview_ro.is_error is False
                assert preview_ro.structured_content is not None
                assert preview_ro.structured_content["claim_id"] == "repo_mcp_bridge"

                ret = await session.call_tool("retrieve_context", {"query": "WorkspaceOwner", "policy": "strict"})
                assert ret.is_error is False
                assert "repo_single_owner" in json.dumps(ret.structured_content)

                blocked = await session.call_tool(
                    "report_change",
                    {"source_id": "pyproject-toml", "uri": "./pyproject.toml", "content": "version = '0.2.0'"},
                )
                assert blocked.is_error is True

        rw_params = StdioServerParameters(
            command=sys.executable,
            args=[
                "-m",
                "reval.cli",
                "mcp",
                "--db",
                str(db_file),
                "--workspace",
                init_mod.DOGFOOD_WORKSPACE_ID,
                "--standalone",
            ],
        )
        async with stdio_client(rw_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                changed = await session.call_tool(
                    "report_change",
                    {
                        "source_id": "pyproject-toml",
                        "uri": "./pyproject.toml",
                        "content": "[project]\nname = 'reval-engine'\nrequires-python = '>=3.12'\n",
                    },
                )
                assert changed.is_error is False
                assert changed.structured_content is not None
                assert "repo_pkg_runtime" in changed.structured_content["directly_stale_claims"]
                assert "repo_mcp_bridge" in changed.structured_content["cascaded_stale_claims"]

                impact = await session.call_tool("analyze_impact", {"source_id": "pyproject-toml"})
                assert impact.is_error is False
                assert impact.structured_content is not None
                impact_ids = {p["target_id"] for p in impact.structured_content["affected_claims"]}
                assert {"repo_pkg_runtime", "repo_mcp_bridge"} <= impact_ids

                chk = await session.call_tool("check_context", {"target_id": "repo_mcp_bridge"})
                assert chk.structured_content is not None
                assert chk.structured_content["strict_eligible"] is False

                preview_rw = await session.call_tool("preview_repair", {"claim_id": "repo_pkg_runtime"})
                assert preview_rw.is_error is False
                assert preview_rw.structured_content is not None
                assert preview_rw.structured_content["active_revision_id"]
                assert len(preview_rw.structured_content["downstream_dependents"]) >= 1
                assert isinstance(preview_rw.structured_content["requires_human_review"], bool)

    anyio.run(_run_stdio)
