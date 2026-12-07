"""Unit and integration tests for Reval Sentinel filesystem monitoring."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from reval import ClaimStatus, DependencySemantics, DependencySpec, Reval, WorkspaceOwner
from reval.sentinel import SentinelWatcher, is_excluded_path, resolve_workspace_path, sync_file, sync_workspace_sources


def test_sentinel_excludes_secrets_artifacts_and_path_traversal(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("API_KEY=secret", encoding="utf-8")
    (tmp_path / "private.pem").write_text("PRIVATE KEY", encoding="utf-8")
    (tmp_path / "workspace.rl").write_text("binary", encoding="utf-8")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "HEAD").write_text("ref: main", encoding="utf-8")
    (tmp_path / ".revalignore").write_text("*.generated.md\n", encoding="utf-8")
    (tmp_path / "notes.generated.md").write_text("skip", encoding="utf-8")

    assert is_excluded_path(tmp_path / ".env", tmp_path)[0] is True
    assert is_excluded_path(tmp_path / "private.pem", tmp_path)[0] is True
    assert is_excluded_path(tmp_path / "workspace.rl", tmp_path)[0] is True
    assert is_excluded_path(tmp_path / ".git" / "HEAD", tmp_path)[0] is True

    with Reval.open(":memory:") as rv:
        with pytest.raises(ValueError, match="Refusing to ingest"):
            sync_file(rv, source_id="env", file_path=tmp_path / ".env", workspace_root=tmp_path)
        with pytest.raises(ValueError, match="Refusing to ingest"):
            sync_file(rv, source_id="gen", file_path=tmp_path / "notes.generated.md", workspace_root=tmp_path)
        with pytest.raises(ValueError, match="escapes workspace root"):
            resolve_workspace_path(tmp_path, "../outside.md")


def test_sentinel_sync_atomic_save_delete_and_watch(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    auth_file = docs / "auth.md"
    auth_file.write_text("# Authentication\nUse HS256 JWT.\n", encoding="utf-8")

    db_path = tmp_path / "reval.rl"
    with WorkspaceOwner(db_path) as owner:
        def _setup(rv: Reval) -> None:
            sync_file(rv, source_id="auth-doc", file_path=auth_file, workspace_root=tmp_path)
            rv.remember(
                claim_id="c_auth",
                subject="auth",
                predicate="alg",
                object_value="HS256",
                statement="Uses HS256.",
                source_id="auth-doc",
            )
            rv.remember(
                claim_id="c_gw",
                subject="gw",
                predicate="mode",
                object_value="HS256",
                statement="Gateway validates HS256.",
                source_id="auth-doc",
                depends_on=[DependencySpec("c_auth", DependencySemantics.DERIVED_FROM)],
            )

        owner.submit(_setup)

        # Idempotent sync produces changed=False
        idle = owner.submit(lambda rv: sync_workspace_sources(rv, workspace_root=tmp_path))
        assert len(idle) == 1
        assert idle[0].changed is False

        # Start debounced watcher and simulate an atomic editor save (write tmp -> replace target)
        events = []
        watcher = SentinelWatcher(
            owner,
            workspace_root=tmp_path,
            watch_paths=[docs],
            debounce_seconds=0.15,
            on_results=events.extend,
        )
        watcher.start()
        try:
            tmp_edit = docs / "auth.md.tmp"
            tmp_edit.write_text("# Authentication\nUse RS256 OAuth2 + JWKS.\n", encoding="utf-8")
            tmp_edit.replace(auth_file)

            deadline = time.monotonic() + 4.0
            while time.monotonic() < deadline and not events:
                time.sleep(0.05)

            assert len(events) >= 1
            assert owner.submit(lambda rv: rv.inspect("c_auth")["record"]["status"]) == ClaimStatus.STALE.value
            assert owner.submit(lambda rv: rv.inspect("c_gw")["record"]["status"]) == ClaimStatus.STALE.value

            # Simulate file deletion -> source marked unavailable, claims stale (not false)
            auth_file.unlink()
            deadline = time.monotonic() + 4.0
            while time.monotonic() < deadline:
                srcs = {s["id"]: s for s in owner.submit(lambda rv: rv.list_sources())}
                if srcs["auth-doc"]["status"] == "unavailable":
                    break
                time.sleep(0.05)

            srcs = {s["id"]: s for s in owner.submit(lambda rv: rv.list_sources())}
            assert srcs["auth-doc"]["status"] == "unavailable"
        finally:
            watcher.stop()
