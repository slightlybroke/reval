"""Single-owner database thread abstraction and local server discovery bridge."""

from __future__ import annotations

import asyncio
import json
import os
import queue
import secrets
import threading
from collections import deque
from concurrent.futures import Future
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, TypeVar

import httpx

if TYPE_CHECKING:
    from reval.engine import Reval

T = TypeVar("T")


@dataclass
class _WorkItem:
    fn: Callable[[Reval], Any]
    future: Future[Any]
    activity_note: str | None = None


class WorkspaceOwner:
    """Dedicated single-thread owner serializing all reads and writes to one Relate store."""

    def __init__(
        self,
        database: str | Path,
        *,
        workspace_id: str = "engineering",
        read_only: bool = False,
    ) -> None:
        self.database = str(database)
        self.workspace_id = workspace_id
        self.read_only = read_only
        self._queue: queue.Queue[_WorkItem | None] = queue.Queue()
        self._startup_future: Future[None] = Future()
        self._closed = False
        self._seq = 0
        self._activity: deque[dict[str, Any]] = deque(maxlen=250)
        self._lock = threading.Lock()
        self._thread = threading.Thread(
            target=self._run,
            name=f"reval-db-owner-{Path(self.database).name or 'memory'}",
            daemon=True,
        )
        self._thread.start()
        self._startup_future.result()

    @property
    def sequence(self) -> int:
        with self._lock:
            return self._seq

    def recent_activity(self, since_seq: int = 0) -> dict[str, Any]:
        with self._lock:
            items = [item for item in self._activity if item["seq"] > since_seq]
            return {"seq": self._seq, "items": items}

    def record_activity(self, category: str, summary: str, payload: dict[str, Any] | None = None) -> None:
        with self._lock:
            self._seq += 1
            self._activity.appendleft(
                {
                    "seq": self._seq,
                    "category": category,
                    "summary": summary,
                    "timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
                    "payload": payload or {},
                }
            )

    def _run(self) -> None:
        from reval.engine import Reval

        rv: Reval | None = None
        try:
            rv = Reval.open(self.database, workspace_id=self.workspace_id, read_only=self.read_only)
        except Exception as exc:
            self._startup_future.set_exception(exc)
            return

        self._startup_future.set_result(None)
        try:
            while True:
                item = self._queue.get()
                if item is None:
                    break
                try:
                    result = item.fn(rv)
                    if item.activity_note:
                        self.record_activity("mutation", item.activity_note)
                    item.future.set_result(result)
                except Exception as exc:
                    item.future.set_exception(exc)
        finally:
            if rv is not None:
                rv.close()

    def submit(self, fn: Callable[[Reval], T], *, activity_note: str | None = None) -> T:
        """Execute `fn(rv)` synchronously on the dedicated owner thread."""
        if self._closed:
            raise RuntimeError("WorkspaceOwner is closed.")
        fut: Future[T] = Future()
        self._queue.put(_WorkItem(fn=fn, future=fut, activity_note=activity_note))
        return fut.result()

    async def asubmit(self, fn: Callable[[Reval], T], *, activity_note: str | None = None) -> T:
        """Execute `fn(rv)` asynchronously on the dedicated owner thread."""
        if self._closed:
            raise RuntimeError("WorkspaceOwner is closed.")
        fut: Future[T] = Future()
        self._queue.put(_WorkItem(fn=fn, future=fut, activity_note=activity_note))
        return await asyncio.wrap_future(fut)

    def close(self, timeout: float = 5.0) -> None:
        if self._closed:
            return
        self._closed = True
        self._queue.put(None)
        self._thread.join(timeout=timeout)

    def __enter__(self) -> WorkspaceOwner:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def server_metadata_path(db_path: str | Path) -> Path:
    """Return path to the runtime server discovery sidecar for a `.rl` file."""
    resolved = Path(db_path).resolve()
    return resolved.with_name(f"{resolved.name}.server.json")


def write_server_metadata(
    db_path: str | Path,
    *,
    url: str,
    workspace_id: str,
    token: str | None = None,
) -> tuple[Path, str]:
    """Persist runtime server endpoint and ephemeral token next to the `.rl` file."""
    meta_path = server_metadata_path(db_path)
    tok = token or secrets.token_urlsafe(24)
    payload = {
        "pid": os.getpid(),
        "url": url.rstrip("/"),
        "db_path": str(Path(db_path).resolve()),
        "workspace_id": workspace_id,
        "token": tok,
        "started_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    }
    meta_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return meta_path, tok


def remove_server_metadata(db_path: str | Path) -> None:
    meta_path = server_metadata_path(db_path)
    if meta_path.exists():
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            if data.get("pid") == os.getpid():
                meta_path.unlink(missing_ok=True)
        except OSError:
            pass


def discover_active_server(db_path: str | Path) -> dict[str, Any] | None:
    """Detect an active Reval server owning `db_path`, cleaning up stale sidecars."""
    if str(db_path) == ":memory:":
        return None
    meta_path = server_metadata_path(db_path)
    if not meta_path.exists():
        return None
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        url = str(meta["url"]).rstrip("/")
        resp = httpx.get(f"{url}/api/health", timeout=0.6)
        if resp.status_code == 200:
            return meta
    except Exception:
        pass
    # Clean stale sidecar if PID is clearly gone or unreachable
    try:
        meta_path.unlink(missing_ok=True)
    except OSError:
        pass
    return None


class RemoteWorkspaceClient:
    """HTTP bridge allowing CLI and MCP clients to query/mutate an active Reval server."""

    def __init__(self, base_url: str, *, token: str | None = None, client_name: str = "reval-cli") -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.client_name = client_name

    def _headers(self) -> dict[str, str]:
        headers = {"X-Reval-Client": self.client_name}
        if self.token:
            headers["X-Reval-Token"] = self.token
        return headers

    def request(self, method: str, path: str, *, params: dict[str, Any] | None = None, json_body: dict[str, Any] | None = None) -> Any:
        clean_params = {k: v for k, v in (params or {}).items() if v is not None}
        with httpx.Client(timeout=15.0) as client:
            resp = client.request(
                method,
                f"{self.base_url}{path}",
                params=clean_params,
                json=json_body,
                headers=self._headers(),
            )
        if resp.status_code >= 400:
            try:
                detail = resp.json().get("error") or resp.json().get("detail") or resp.text
            except Exception:
                detail = resp.text
            raise RuntimeError(f"Server error ({resp.status_code}): {detail}")
        return resp.json()

    def health(self) -> dict[str, Any]:
        return self.request("GET", "/api/health")

    def inspect(self, target_id: str) -> dict[str, Any]:
        return self.request("GET", f"/api/inspect/{target_id}")

    def check_context(self, target_id: str) -> dict[str, Any]:
        return self.request("GET", f"/api/check/{target_id}")

    def impact(self, source_id: str) -> dict[str, Any]:
        return self.request("GET", f"/api/impact/{source_id}")

    def retrieve(
        self,
        query: str,
        *,
        policy: str = "strict",
        environment: str | None = None,
        as_of: str | None = None,
        historical_mode: str = "known_at",
    ) -> dict[str, Any]:
        return self.request(
            "GET",
            "/api/retrieve",
            params={
                "q": query,
                "policy": policy,
                "env": environment,
                "as_of": as_of,
                "historical_mode": historical_mode,
            },
        )

    def register_source(self, source_id: str, uri: str, content: str, title: str | None = None) -> dict[str, Any]:
        return self.request(
            "POST",
            f"/api/sources/{source_id}/update",
            json_body={"uri": uri, "content": content, "title": title},
        )

    def remember(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.request("POST", "/api/claims", json_body=payload)

    def record_decision(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.request("POST", "/api/decisions", json_body=payload)

    def repair(self, claim_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self.request("POST", f"/api/repairs/{claim_id}", json_body=payload)

    def resolve_dispute(self, winning_claim_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self.request("POST", f"/api/disputes/{winning_claim_id}/resolve", json_body=payload)

    def remediate_decision(self, decision_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self.request("POST", f"/api/decisions/{decision_id}/remediate", json_body=payload)

    def request_revalidation(self, claim_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self.request("POST", f"/api/claims/{claim_id}/revalidate", json_body=payload)

    def assurance(self) -> dict[str, Any]:
        return self.request("GET", "/api/assurance")

    def propose_repair(self, claim_id: str, *, use_ai: bool = False) -> dict[str, Any]:
        return self.request("GET", f"/api/repairs/{claim_id}/proposal", params={"use_ai": "true" if use_ai else "false"})

    def discover(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.request("POST", "/api/discover", json_body=payload)

    def candidates(self, status: str = "pending") -> dict[str, Any]:
        return self.request("GET", "/api/candidates", params={"status": status})

    def accept_candidate(self, candidate_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self.request("POST", f"/api/candidates/{candidate_id}/accept", json_body=payload)

    def reject_candidate(self, candidate_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self.request("POST", f"/api/candidates/{candidate_id}/reject", json_body=payload)
