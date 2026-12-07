"""Reval Sentinel: deterministic local filesystem monitoring and source synchronization."""

from __future__ import annotations

import fnmatch
import os
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from reval.models import SourceUpdateResult
from reval.owner import WorkspaceOwner

if TYPE_CHECKING:
    from reval.engine import Reval

IGNORED_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "dist",
        "build",
    }
)

SECRET_OR_ARTIFACT_PATTERNS: tuple[str, ...] = (
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*.jks",
    "id_rsa*",
    "id_ed25519*",
    "*credentials*",
    "*secret*",
    "*.rl",
    "*.rl.*",
    "*.db",
    "*.sqlite",
    "*.sqlite3",
    "*.tmp",
    "*.temp",
    "*.swp",
    "*.swo",
    "*~",
    "*.lock",
)


def load_ignore_patterns(workspace_root: Path, extra_patterns: list[str] | None = None) -> list[str]:
    """Load ignore globs from optional `.revalignore` plus caller patterns."""
    patterns: list[str] = []
    ignore_file = workspace_root / ".revalignore"
    if ignore_file.is_file():
        for raw in ignore_file.read_text(encoding="utf-8").splitlines():
            stripped = raw.strip()
            if stripped and not stripped.startswith("#"):
                patterns.append(stripped)
    if extra_patterns:
        patterns.extend(extra_patterns)
    return patterns


def resolve_workspace_path(workspace_root: Path, candidate: str | Path) -> Path:
    """Resolve `candidate` strictly inside `workspace_root`, rejecting path traversal."""
    root = workspace_root.resolve()
    raw = Path(candidate)
    resolved = (raw if raw.is_absolute() else (root / raw)).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(f"Path '{candidate}' escapes workspace root '{root}'.")
    return resolved


def is_excluded_path(
    path: Path,
    workspace_root: Path,
    *,
    ignore_patterns: list[str] | None = None,
) -> tuple[bool, str | None]:
    """Check whether `path` is a secret, database artifact, dependency dir, or ignored file."""
    root = workspace_root.resolve()
    try:
        rel = path.resolve().relative_to(root)
    except ValueError:
        return True, "outside workspace root"

    for part in rel.parts:
        if part in IGNORED_DIRS:
            return True, f"ignored directory '{part}'"

    name_lower = path.name.lower()
    rel_posix = rel.as_posix().lower()
    for pat in SECRET_OR_ARTIFACT_PATTERNS:
        if fnmatch.fnmatch(name_lower, pat.lower()) or fnmatch.fnmatch(rel_posix, pat.lower()):
            return True, f"excluded secret or artifact pattern '{pat}'"

    for pat in ignore_patterns or []:
        if fnmatch.fnmatch(name_lower, pat.lower()) or fnmatch.fnmatch(rel_posix, pat.lower()):
            return True, f"matched ignore pattern '{pat}'"

    return False, None


def _to_workspace_uri(file_path: Path, workspace_root: Path) -> str:
    rel = file_path.resolve().relative_to(workspace_root.resolve())
    return f"./{rel.as_posix()}"


def prepare_workspace_file(
    file_path: str | Path,
    workspace_root: str | Path,
    *,
    ignore_patterns: list[str] | None = None,
) -> tuple[Path, str, str]:
    """Validate, read, and normalize a workspace file safely inside `workspace_root`."""
    root = Path(workspace_root).resolve()
    raw = Path(file_path)
    joined = raw if raw.is_absolute() else (root / raw)
    if joined.is_symlink():
        resolved_link = joined.resolve()
        if not resolved_link.is_relative_to(root):
            raise ValueError(f"Symlink '{file_path}' escapes workspace root '{root}'.")

    resolved = resolve_workspace_path(root, file_path)
    patterns = load_ignore_patterns(root, ignore_patterns)
    excluded, reason = is_excluded_path(resolved, root, ignore_patterns=patterns)
    if excluded:
        raise ValueError(f"Refusing to ingest '{file_path}': {reason}.")
    if not resolved.is_file():
        raise FileNotFoundError(f"Source file not found: '{resolved}'.")

    try:
        content = resolved.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Source file '{resolved}' is binary or non-UTF-8 and cannot be ingested.") from exc

    return resolved, _to_workspace_uri(resolved, root), content


def sync_file(
    rv: Reval,
    *,
    source_id: str,
    file_path: str | Path,
    workspace_root: str | Path,
    title: str | None = None,
    ignore_patterns: list[str] | None = None,
) -> SourceUpdateResult:
    """Safely read and synchronize a workspace file into Reval as a SourceRevision."""
    resolved, uri, content = prepare_workspace_file(
        file_path, workspace_root, ignore_patterns=ignore_patterns
    )
    return rv.register_source(
        source_id=source_id,
        uri=uri,
        content=content,
        title=title or resolved.name,
    )


def sync_workspace_sources(
    rv: Reval,
    *,
    workspace_root: str | Path,
    ignore_patterns: list[str] | None = None,
) -> list[SourceUpdateResult]:
    """Scan all registered file-backed sources in `rv` against disk, handling updates and deletions."""
    root = Path(workspace_root).resolve()
    patterns = load_ignore_patterns(root, ignore_patterns)
    results: list[SourceUpdateResult] = []

    for src in rv.list_sources():
        uri = src.get("uri") or ""
        if not uri or "://" in uri:
            continue
        try:
            resolved = resolve_workspace_path(root, uri)
        except ValueError:
            continue

        excluded, _ = is_excluded_path(resolved, root, ignore_patterns=patterns)
        if excluded:
            continue

        if not resolved.is_file():
            if src.get("status") != "unavailable":
                results.append(
                    rv.mark_source_unavailable(
                        src["id"],
                        reason=f"Tracked file '{uri}' missing or renamed on disk",
                    )
                )
            continue

        try:
            content = resolved.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue

        res = rv.register_source(
            source_id=src["id"],
            uri=_to_workspace_uri(resolved, root),
            content=content,
            title=src.get("title"),
        )
        results.append(res)

    return results


def derive_source_id(file_path: Path, workspace_root: Path) -> str:
    """Create a deterministic, readable source ID from a relative file path."""
    rel = file_path.resolve().relative_to(workspace_root.resolve()).as_posix()
    slug = "".join(ch if ch.isalnum() else "-" for ch in rel.lower()).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug[:64] or "source"


class SentinelWatcher:
    """Debounced Watchdog watcher syncing tracked files through a WorkspaceOwner."""

    def __init__(
        self,
        owner: WorkspaceOwner,
        *,
        workspace_root: str | Path,
        watch_paths: list[str | Path] | None = None,
        auto_register: bool = False,
        debounce_seconds: float = 0.35,
        ignore_patterns: list[str] | None = None,
        on_results: Callable[[list[SourceUpdateResult]], None] | None = None,
    ) -> None:
        self.owner = owner
        self.workspace_root = Path(workspace_root).resolve()
        self.watch_paths = [
            resolve_workspace_path(self.workspace_root, p) for p in (watch_paths or [self.workspace_root])
        ]
        self.auto_register = auto_register
        self.debounce_seconds = debounce_seconds
        self.ignore_patterns = load_ignore_patterns(self.workspace_root, ignore_patterns)
        self.on_results = on_results

        self._lock = threading.Lock()
        self._pending_paths: set[Path] = set()
        self._timer: threading.Timer | None = None
        self._observer: Any = None
        self._stopped = False

    def initial_sync(self) -> list[SourceUpdateResult]:
        """Run an initial scan reconciling registered sources and optional auto-registered files."""
        results = self.owner.submit(
            lambda rv: sync_workspace_sources(
                rv,
                workspace_root=self.workspace_root,
                ignore_patterns=self.ignore_patterns,
            )
        )
        if self.auto_register:
            extra = self._register_discovered_files()
            results.extend(extra)
        changed = [r for r in results if r.changed]
        if changed:
            self.owner.record_activity(
                "sentinel",
                f"Initial sync detected {len(changed)} source update(s)",
                {"sources": [r.source_id for r in changed]},
            )
        if self.on_results and changed:
            self.on_results(changed)
        return results

    def _register_discovered_files(self) -> list[SourceUpdateResult]:
        discovered: list[Path] = []
        for base in self.watch_paths:
            if base.is_symlink() and not base.resolve().is_relative_to(self.workspace_root):
                continue
            if base.is_file():
                discovered.append(base)
            elif base.is_dir():
                for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
                    dirnames[:] = [
                        d
                        for d in dirnames
                        if d not in IGNORED_DIRS
                        and not (Path(dirpath) / d).is_symlink()
                        and not is_excluded_path(
                            Path(dirpath) / d, self.workspace_root, ignore_patterns=self.ignore_patterns
                        )[0]
                    ]
                    for fname in filenames:
                        child = Path(dirpath) / fname
                        if child.is_symlink() and not child.resolve().is_relative_to(self.workspace_root):
                            continue
                        if child.is_file():
                            excluded, _ = is_excluded_path(
                                child, self.workspace_root, ignore_patterns=self.ignore_patterns
                            )
                            if not excluded:
                                discovered.append(child)

        def _apply(rv: Reval) -> list[SourceUpdateResult]:
            by_uri = {
                resolve_workspace_path(self.workspace_root, s["uri"]): s["id"]
                for s in rv.list_sources()
                if s.get("uri") and "://" not in s["uri"]
            }
            out: list[SourceUpdateResult] = []
            for path in discovered:
                resolved = path.resolve()
                if resolved in by_uri:
                    continue
                sid = derive_source_id(resolved, self.workspace_root)
                try:
                    out.append(
                        sync_file(
                            rv,
                            source_id=sid,
                            file_path=resolved,
                            workspace_root=self.workspace_root,
                            ignore_patterns=self.ignore_patterns,
                        )
                    )
                except ValueError:
                    continue
            return out

        return self.owner.submit(_apply)

    def _schedule_path(self, raw_path: str | Path) -> None:
        try:
            resolved = resolve_workspace_path(self.workspace_root, raw_path)
        except ValueError:
            return
        excluded, _ = is_excluded_path(resolved, self.workspace_root, ignore_patterns=self.ignore_patterns)
        if excluded:
            return
        with self._lock:
            if self._stopped:
                return
            self._pending_paths.add(resolved)
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(self.debounce_seconds, self.flush_pending)
            self._timer.daemon = True
            self._timer.start()

    def flush_pending(self) -> list[SourceUpdateResult]:
        """Process all debounced path events atomically through the WorkspaceOwner."""
        with self._lock:
            paths = sorted(self._pending_paths)
            self._pending_paths.clear()
            self._timer = None

        if not paths:
            return []

        def _process(rv: Reval) -> list[SourceUpdateResult]:
            sources = rv.list_sources()
            uri_to_source: dict[Path, dict[str, Any]] = {}
            for src in sources:
                uri = src.get("uri") or ""
                if uri and "://" not in uri:
                    try:
                        uri_to_source[resolve_workspace_path(self.workspace_root, uri)] = src
                    except ValueError:
                        continue

            results: list[SourceUpdateResult] = []
            for path in paths:
                matched = uri_to_source.get(path)
                if not path.exists():
                    if matched and matched.get("status") != "unavailable":
                        results.append(
                            rv.mark_source_unavailable(
                                matched["id"],
                                reason=f"Watched file '{matched['uri']}' removed or renamed",
                            )
                        )
                    continue
                if not path.is_file():
                    continue
                sid = matched["id"] if matched else (derive_source_id(path, self.workspace_root) if self.auto_register else None)
                if not sid:
                    continue
                try:
                    results.append(
                        sync_file(
                            rv,
                            source_id=sid,
                            file_path=path,
                            workspace_root=self.workspace_root,
                            ignore_patterns=self.ignore_patterns,
                        )
                    )
                except (ValueError, FileNotFoundError):
                    continue
            return results

        results = self.owner.submit(_process)
        changed = [r for r in results if r.changed]
        if changed:
            self.owner.record_activity(
                "sentinel",
                f"Detected {len(changed)} changed source(s): {', '.join(r.source_id for r in changed)}",
                {"sources": [r.source_id for r in changed]},
            )
            if self.on_results:
                self.on_results(changed)
        return results

    def start(self) -> None:
        self.initial_sync()
        handler = _WatchHandler(self)
        observer = Observer()
        scheduled: set[Path] = set()
        for target in self.watch_paths:
            watch_dir = target if target.is_dir() else target.parent
            if watch_dir.exists() and watch_dir not in scheduled:
                observer.schedule(handler, str(watch_dir), recursive=True)
                scheduled.add(watch_dir)
        observer.start()
        self._observer = observer

    def stop(self) -> None:
        with self._lock:
            self._stopped = True
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None
        if self._observer is not None:
            self._observer.stop()
            self._observer.join(timeout=5.0)
            self._observer = None

    def run_forever(self) -> None:
        self.start()
        try:
            while True:
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        finally:
            self.stop()


class _WatchHandler(FileSystemEventHandler):
    def __init__(self, watcher: SentinelWatcher) -> None:
        self._watcher = watcher

    def on_modified(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._watcher._schedule_path(event.src_path)

    def on_created(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._watcher._schedule_path(event.src_path)

    def on_deleted(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._watcher._schedule_path(event.src_path)

    def on_moved(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._watcher._schedule_path(event.src_path)
            if getattr(event, "dest_path", None):
                self._watcher._schedule_path(event.dest_path)
