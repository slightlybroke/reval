"""Embedded Relate graph storage wrapper with schema migrations and lock handling."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import relate
from relate.exceptions import OperationalError


SCHEMA_VERSION = 2

SCHEMA_CONSTRAINTS: tuple[str, ...] = (
    "CREATE CONSTRAINT IF NOT EXISTS FOR (w:Workspace) REQUIRE w.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (s:Source) REQUIRE s.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (r:SourceRevision) REQUIRE r.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (e:Evidence) REQUIRE e.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (c:Claim) REQUIRE c.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (cr:ContextRevision) REQUIRE cr.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (st:StateTransition) REQUIRE st.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (re:ResolutionEvent) REQUIRE re.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (d:Decision) REQUIRE d.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (t:RepairTask) REQUIRE t.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (i:InvalidationEvent) REQUIRE i.id IS UNIQUE",
    "CREATE CONSTRAINT IF NOT EXISTS FOR (cc:ContextCandidate) REQUIRE cc.id IS UNIQUE",
)


class StoreLockedError(RuntimeError):
    """Raised when another active process owns the single-file Relate lock."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class RelateStore:
    """Thin PEP 249 wrapper over an embedded single-file or in-memory Relate store."""

    def __init__(self, database: str | Path = ":memory:", *, read_only: bool = False) -> None:
        self.database = str(database)
        self.read_only = read_only
        if not read_only and self.database != ":memory:":
            Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        try:
            self._conn = relate.connect(self.database, read_only=read_only)
        except OperationalError as exc:
            msg = str(exc)
            if "locked" in msg.lower():
                raise StoreLockedError(
                    f"Relate store '{self.database}' is currently locked by another running Reval process. "
                    "Route requests through the active server or stop the owning process first."
                ) from exc
            raise
        if not read_only:
            self._ensure_schema()
            self._migrate_legacy_records()

    def _ensure_schema(self) -> None:
        for ddl in SCHEMA_CONSTRAINTS:
            self._conn.execute(ddl)

    def _migrate_legacy_records(self) -> None:
        """Backwards-compatibly upgrade legacy Claim and Decision nodes to schema v2."""
        now = _utc_now()
        with self.transaction():
            legacy_claims = self.query(
                """
                MATCH (c:Claim)
                WHERE c.confidence IS NULL
                   OR c.authority IS NULL
                   OR c.freshness_state IS NULL
                   OR c.recorded_at IS NULL
                RETURN c.id AS id,
                       c.status AS status,
                       c.revision AS revision,
                       c.subject AS subject,
                       c.predicate AS predicate,
                       c.object_value AS object_value,
                       c.statement AS statement,
                       c.environment AS environment,
                       c.observed_at AS observed_at,
                       c.valid_from AS valid_from,
                       c.verified_at AS verified_at,
                       c.stale_reason AS stale_reason
                """
            )
            for row in legacy_claims:
                status = row["status"] or "unverified"
                freshness = (
                    "fresh"
                    if status == "verified"
                    else ("stale" if status == "stale" else ("expired" if status in {"invalid", "superseded", "archived"} else "unknown"))
                )
                confidence = 0.7 if status == "verified" else 0.4
                observed = row["observed_at"] or now
                valid_from = row["valid_from"] or observed
                self.execute(
                    """
                    MATCH (c:Claim {id: $id})
                    SET c.freshness_state = coalesce(c.freshness_state, $freshness),
                        c.confidence = coalesce(c.confidence, $confidence),
                        c.authority = coalesce(c.authority, 'secondary'),
                        c.recorded_at = coalesce(c.recorded_at, $recorded_at),
                        c.valid_from = coalesce(c.valid_from, $valid_from),
                        c.required_evidence = coalesce(c.required_evidence, 1)
                    """,
                    {
                        "id": row["id"],
                        "freshness": freshness,
                        "confidence": confidence,
                        "recorded_at": observed,
                        "valid_from": valid_from,
                    },
                )

                rev_num = int(row["revision"] or 1)
                cr_id = f"cr_{row['id']}_r{rev_num}"
                self.execute(
                    """
                    MATCH (c:Claim {id: $id})
                    MERGE (cr:ContextRevision {id: $cr_id})
                    ON CREATE SET
                        cr.claim_id = $id,
                        cr.revision = $rev,
                        cr.subject = $subject,
                        cr.predicate = $predicate,
                        cr.object_value = $object_value,
                        cr.statement = $statement,
                        cr.environment = $environment,
                        cr.authority = 'secondary',
                        cr.confidence = $confidence,
                        cr.valid_from = $valid_from,
                        cr.observed_at = $observed_at,
                        cr.recorded_at = $recorded_at
                    MERGE (c)-[:HAS_REVISION]->(cr)
                    """,
                    {
                        "id": row["id"],
                        "cr_id": cr_id,
                        "rev": rev_num,
                        "subject": row["subject"] or "",
                        "predicate": row["predicate"] or "",
                        "object_value": row["object_value"] or "",
                        "statement": row["statement"] or "",
                        "environment": row["environment"] or "production",
                        "confidence": confidence,
                        "valid_from": valid_from,
                        "observed_at": observed,
                        "recorded_at": observed,
                    },
                )

                has_trans = self.single(
                    """
                    MATCH (c:Claim {id: $id})-[:HAS_TRANSITION]->(st:StateTransition)
                    RETURN count(st) AS n
                    """,
                    {"id": row["id"]},
                )
                if not has_trans or int(has_trans["n"]) == 0:
                    st_id = f"st_mig_{row['id']}_{rev_num}"
                    self.execute(
                        """
                        MATCH (c:Claim {id: $id})
                        CREATE (st:StateTransition {
                            id: $st_id,
                            claim_id: $id,
                            from_status: null,
                            to_status: $status,
                            freshness_state: $freshness,
                            reason: coalesce($reason, 'Migrated baseline state'),
                            actor: 'schema_migration',
                            revision: $rev,
                            effective_at: $effective_at,
                            recorded_at: $recorded_at,
                            seq: 0
                        })
                        CREATE (c)-[:HAS_TRANSITION]->(st)
                        """,
                        {
                            "id": row["id"],
                            "st_id": st_id,
                            "status": status,
                            "freshness": freshness,
                            "reason": row["stale_reason"],
                            "rev": rev_num,
                            "effective_at": valid_from,
                            "recorded_at": observed,
                        },
                    )

            # Migrate legacy executed decisions marked 'needs_review' -> 'remediation_required'
            self.execute(
                """
                MATCH (d:Decision)
                WHERE d.execution_status = 'executed' AND d.integrity_status = 'needs_review'
                SET d.integrity_status = 'remediation_required'
                """
            )
            self.execute(
                """
                MATCH (w:Workspace)
                SET w.schema_version = $version
                """,
                {"version": SCHEMA_VERSION},
            )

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
