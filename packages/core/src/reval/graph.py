"""Embedded Relate graph storage wrapper."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import relate


SCHEMA_CONSTRAINTS: tuple[str, ...] = (
    "CREATE CONSTRAINT IF NOT EXISTS FOR (w:Workspace) REQUIRE w.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (s:Source) REQUIRE s.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (r:SourceRevision) REQUIRE r.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (e:Evidence) REQUIRE e.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (c:Claim) REQUIRE c.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (d:Decision) REQUIRE d.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (t:RepairTask) REQUIRE t.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (i:InvalidationEvent) REQUIRE i.id IS UNIQUE",
)


class RelateStore:
    """Thin PEP 249 wrapper over an embedded single-file or in-memory Relate store."""

    def __init__(self, database: str | Path = ":memory:", *, read_only: bool = False) -> None:
        self.database = str(database)
        self.read_only = read_only
        if not read_only and self.database != ":memory:":
            Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        self._conn = relate.connect(self.database, read_only=read_only)
        if not read_only:
            self._ensure_schema()

    def _ensure_schema(self) -> None:
        for ddl in SCHEMA_CONSTRAINTS:
            self._conn.execute(ddl)

    def query(self, cypher: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Execute a parameterized Cypher query and return row dictionaries."""
        cursor = self._conn.execute(cypher, params or {})
        return cursor.data()

    def single(self, cypher: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
        """Execute a parameterized Cypher query and return the first row, if present."""
        rows = self.query(cypher, params)
        return rows[0] if rows else None

    def execute(self, cypher: str, params: dict[str, Any] | None = None) -> None:
        """Execute a parameterized Cypher write statement."""
        self._conn.execute(cypher, params or {})

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Group multiple Cypher statements into a single atomic Relate transaction."""
        if self.read_only:
            raise PermissionError("Cannot start a write transaction on a read-only Relate store.")
        prev = self._conn.autocommit
        self._conn.autocommit = False
        try:
            yield
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise
        finally:
            self._conn.autocommit = prev

    def close(self) -> None:
        """Close the underlying Relate connection."""
        self._conn.close()
