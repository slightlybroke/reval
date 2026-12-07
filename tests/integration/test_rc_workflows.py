"""Integration tests for simultaneous Studio/API, Sentinel, CLI, MCP, and crash recovery."""

from __future__ import annotations

import json
import socket
import threading
import time
from pathlib import Path

import anyio
import httpx
import pytest
import uvicorn

from reval import ClaimStatus
from reval.api import create_app
from reval.cli import main as cli_main
from reval.mcp_server import mcp_session
from reval.owner import discover_active_server, server_metadata_path
from reval.seed import seed_demo_workspace


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def test_simultaneous_server_sentinel_cli_mcp_and_auth_enforcement(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ws_root = tmp_path / "workspace"
    docs_dir = ws_root / "docs"
    docs_dir.mkdir(parents=True)
    spec_file = docs_dir / "service.md"
    spec_file.write_text("# Spec\nUse TLS 1.3.\n", encoding="utf-8")
    (ws_root / ".env").write_text("SECRET_TOKEN=abc", encoding="utf-8")

    db_file = tmp_path / "live_rc.rl"
    seed_demo_workspace(db_file)
    port = _free_port()
    token = "rc-secret-token"

    app = create_app(
        db_file,
        workspace_id="engineering",
        watch_paths=[docs_dir],
        workspace_root=ws_root,
        host="127.0.0.1",
        port=port,
        api_token=token,
        write_discovery_sidecar=True,
    )
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            try:
                r = httpx.get(f"{base_url}/api/health", timeout=0.5)
                if r.status_code == 200:
                    break
            except Exception:
                time.sleep(0.05)
        else:
            pytest.fail("Timed out waiting for uvicorn Reval server startup")

        assert server_metadata_path(db_file).is_file()

        # 1. API token & Origin enforcement on mutations
        unauth = httpx.post(
            f"{base_url}/api/sources/sync",
            headers={"X-Reval-Client": "reval-test"},
            json={},
        )
        assert unauth.status_code == 401

        bad_origin = httpx.post(
            f"{base_url}/api/sources/sync",
            headers={"Origin": "https://evil.example", "X-Reval-Token": token},
            json={},
        )
        assert bad_origin.status_code == 403

        # 2. CLI remote source-add still rejects secrets locally before touching server
        rc_secret = cli_main(
            ["--db", str(db_file), "--api-token", token, "source-add", "leak", ".env", "--root", str(ws_root)]
        )
        assert rc_secret == 1
        assert "Refusing to ingest" in capsys.readouterr().err

        # 3. Valid CLI remote source-add via auto-discovered sidecar + remember claim via HTTP + MCP read/write
        assert (
            cli_main(
                ["--db", str(db_file), "source-add", "svc-spec", "docs/service.md", "--root", str(ws_root)]
            )
            == 0
        )
        capsys.readouterr()

        claim_resp = httpx.post(
            f"{base_url}/api/claims",
            headers={"X-Reval-Token": token, "X-Reval-Client": "reval-test"},
            json={
                "claim_id": "ctx_svc_tls",
                "subject": "service",
                "predicate": "tls_min",
                "object_value": "1.3",
                "statement": "Service requires TLS 1.3.",
                "source_id": "svc-spec",
            },
        )
        assert claim_resp.status_code == 200

        # 4. Watch Sentinel react on disk while server & MCP run concurrently
        spec_file.write_text("# Spec\nUse TLS 1.3 and mTLS.\n", encoding="utf-8")
        wait_until = time.monotonic() + 5.0
        status_after = ""
        while time.monotonic() < wait_until:
            insp = httpx.get(f"{base_url}/api/inspect/ctx_svc_tls", timeout=1.0).json()
            status_after = insp["record"]["status"]
            if status_after == ClaimStatus.STALE.value:
                break
            time.sleep(0.1)
        assert status_after == ClaimStatus.STALE.value

        # Source revision history endpoint exposes both revisions cleanly
        rev_hist = httpx.get(f"{base_url}/api/sources/svc-spec/revisions", timeout=1.0)
        assert rev_hist.status_code == 200
        revs = rev_hist.json()["revisions"]
        assert [r["revision_number"] for r in revs] == [2, 1]
        assert revs[0]["is_active"] is True

        # 5. MCP bridge connects with explicit --server + --api-token (and enforces --read-only)
        async def _exercise_mcp() -> None:
            with mcp_session(db_file, read_only=True, server_url=base_url, server_token=token) as ro_srv:
                with pytest.raises(Exception) as exc_info:
                    await ro_srv.call_tool(
                        "repair_context",
                        {
                            "claim_id": "ctx_svc_tls",
                            "new_statement": "Blocked",
                            "new_object_value": "x",
                            "source_id": "svc-spec",
                        },
                    )
                assert "read-only" in str(exc_info.value.__cause__ or exc_info.value)
                res = await ro_srv.call_tool("check_context", {"target_id": "ctx_svc_tls"})
                assert res.is_error is False
                assert res.structured_content is not None
                assert res.structured_content["strict_eligible"] is False

            with mcp_session(db_file, read_only=False, server_url=base_url, server_token=token) as rw_srv:
                await rw_srv.call_tool(
                    "repair_context",
                    {
                        "claim_id": "ctx_svc_tls",
                        "new_statement": "Service requires TLS 1.3 and mTLS.",
                        "new_object_value": "1.3_mTLS",
                        "source_id": "svc-spec",
                        "resolution_note": "Repaired live via MCP against active server",
                    },
                )

        anyio.run(_exercise_mcp)

        # 6. CLI explicit --server + --api-token reads repaired claim
        rc_ret = cli_main(
            [
                "--server",
                base_url,
                "--api-token",
                token,
                "retrieve",
                "mTLS",
                "--policy",
                "strict",
                "--json",
            ]
        )
        assert rc_ret == 0
        payload = json.loads(capsys.readouterr().out)
        assert [item["claim_id"] for item in payload["items"]] == ["ctx_svc_tls_v2"]
    finally:
        server.should_exit = True
        thread.join(timeout=8.0)

    # Shutdown cleanly removes discovery sidecar
    assert not server_metadata_path(db_file).exists()


def test_stale_sidecar_cleanup_and_readonly_mcp_missing_store(tmp_path: Path) -> None:
    db_file = tmp_path / "crash_recovery.rl"
    seed_demo_workspace(db_file)

    dead_port = _free_port()
    sidecar = server_metadata_path(db_file)
    sidecar.write_text(
        json.dumps({"pid": 999999, "url": f"http://127.0.0.1:{dead_port}", "token": "stale"}),
        encoding="utf-8",
    )

    assert discover_active_server(db_file) is None
    assert not sidecar.exists()

    missing_db = tmp_path / "does_not_exist.rl"
    with pytest.raises(FileNotFoundError, match="Store not found"):
        with mcp_session(missing_db, read_only=True, standalone=True):
            pass
