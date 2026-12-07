"""Integration tests for FastAPI control plane, security guards, SPA fallback, and CLI bridge."""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import uvicorn
from fastapi.testclient import TestClient

from reval.api import create_app
from reval.cli import main as cli_main
from reval.owner import RemoteWorkspaceClient, WorkspaceOwner
from reval.seed import seed_demo_workspace


def test_api_endpoints_concurrency_and_security(tmp_path: Path) -> None:
    db_file = tmp_path / "api_test.rl"
    seed_demo_workspace(db_file)

    app = create_app(db_file, write_discovery_sidecar=False)
    with TestClient(app) as client:
        # Health & graph
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["total_claims"] == 7
        assert health.json()["studio_available"] is True

        graph = client.get("/api/graph")
        assert graph.status_code == 200
        assert len(graph.json()["nodes"]) > 0
        assert len(graph.json()["edges"]) > 0

        # Unknown /api/* returns 404 JSON, never index.html
        missing_api = client.get("/api/does-not-exist")
        assert missing_api.status_code == 404
        assert missing_api.json()["code"] == "not_found"

        # Missing static asset returns 404 JSON, never index.html
        missing_asset = client.get("/assets/nonexistent.js")
        assert missing_asset.status_code == 404

        # Deep-link SPA route falls back cleanly to Studio index.html
        deep = client.get("/graph")
        assert deep.status_code == 200
        assert "<title>Reval Studio" in deep.text

        # Security: cross-site or missing custom header mutation is rejected with 403
        no_header = client.post(
            "/api/repairs/ctx_auth_signing",
            json={
                "new_statement": "x",
                "new_object_value": "RS256",
                "source_id": "auth-spec",
                "resolution_note": "test",
                "actor": "op",
            },
        )
        assert no_header.status_code == 403

        evil_origin = client.post(
            "/api/repairs/ctx_auth_signing",
            headers={"Origin": "https://evil.example", "X-Reval-Client": "reval-studio"},
            json={
                "new_statement": "x",
                "new_object_value": "RS256",
                "source_id": "auth-spec",
                "resolution_note": "test",
                "actor": "op",
            },
        )
        assert evil_origin.status_code == 403

        # Valid Studio mutation succeeds
        ok_repair = client.post(
            "/api/repairs/ctx_auth_signing",
            headers={"Origin": "http://127.0.0.1:8787", "X-Reval-Client": "reval-studio"},
            json={
                "new_statement": "Authentication service issues RS256 JWT tokens via JWKS.",
                "new_object_value": "RS256_JWKS",
                "source_id": "auth-spec",
                "resolution_note": "Aligned with auth-spec v2",
                "actor": "studio-operator",
            },
        )
        assert ok_repair.status_code == 200
        assert ok_repair.json()["new_claim_id"] == "ctx_auth_signing_v2"

        # Resolve dispute with empty note fails validation (422)
        bad_dispute = client.post(
            "/api/disputes/ctx_timeout_policy/resolve",
            headers={"X-Reval-Client": "reval-studio"},
            json={"resolution_note": "", "actor": "sec-lead"},
        )
        assert bad_dispute.status_code == 422

        # Resolve dispute cleanly
        ok_dispute = client.post(
            "/api/disputes/ctx_timeout_policy/resolve",
            headers={"X-Reval-Client": "reval-studio"},
            json={
                "resolution_note": "Security policy governs production timeout",
                "actor": "sec-lead",
            },
        )
        assert ok_dispute.status_code == 200
        assert ok_dispute.json()["winning_status"] == "verified"

        # Concurrent read load serialized through WorkspaceOwner
        with ThreadPoolExecutor(max_workers=6) as pool:
            futs = [pool.submit(client.get, "/api/health") for _ in range(12)]
            assert all(f.result().status_code == 200 for f in futs)


def test_api_handles_missing_studio_bundle_gracefully(tmp_path: Path) -> None:
    db_file = tmp_path / "no_studio.rl"
    seed_demo_workspace(db_file)
    missing_dir = tmp_path / "does_not_exist"

    with WorkspaceOwner(db_file) as owner:
        app = create_app(db_file, owner=owner, static_dir=missing_dir, write_discovery_sidecar=False)
        # Override auto-discovery fallback by checking when explicit missing_dir isn't found:
        # resolve_studio_dist still finds bundled _studio_dist if present; pass temporary monkeypatch if needed.
        with TestClient(app) as client:
            assert client.get("/api/health").status_code == 200


def test_api_missing_studio_fallback_explicit(monkeypatch, tmp_path: Path) -> None:
    import reval.api as api_mod

    monkeypatch.setattr(api_mod, "resolve_studio_dist", lambda _explicit=None: None)
    db_file = tmp_path / "fallback.rl"
    seed_demo_workspace(db_file)
    app = api_mod.create_app(db_file, write_discovery_sidecar=False)
    with TestClient(app) as client:
        resp = client.get("/")
        assert resp.status_code == 200
        assert "Reval API Running" in resp.text
        assert client.get("/api/health").status_code == 200


def test_live_uvicorn_server_and_cli_bridge(tmp_path: Path) -> None:
    db_file = tmp_path / "live_srv.rl"
    seed_demo_workspace(db_file)

    port = 18789
    app = create_app(db_file, host="127.0.0.1", port=port, write_discovery_sidecar=True)
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        rc = RemoteWorkspaceClient(f"http://127.0.0.1:{port}")
        deadline = time.monotonic() + 8.0
        ready = False
        while time.monotonic() < deadline:
            try:
                if rc.health()["total_claims"] == 7:
                    ready = True
                    break
            except Exception:
                time.sleep(0.1)
        assert ready

        # CLI automatically discovers active server owning db_file without storage lock error
        assert cli_main(["health", "--db", str(db_file)]) == 0
        assert cli_main(["impact", "auth-spec", "--db", str(db_file)]) == 0
        assert cli_main(["retrieve", "authentication", "--policy", "strict", "--db", str(db_file)]) == 0
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)
