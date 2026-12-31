"""Optional, bounded PostgreSQL cache for completed seasons.

Storage is a disposable optimization, never the source of truth. The caller
validates the versioned document and falls back to Sleeper on a cache miss.
"""
import logging
from typing import Any

import psycopg

from app.core.telemetry import telemetry

logger = logging.getLogger(__name__)
MAX_PAYLOAD_BYTES = 2 * 1024 * 1024
MAX_ROWS = 64
TTL_SECONDS = 24 * 60 * 60
# Namespace this advisory lock separately from the nflverse season imports.
_LOCK_ID = 74820341521


class ArchivedHistoryStore:
    def __init__(self, database_url: str) -> None:
        self._database_url = database_url
        self._unavailable = False

    async def _connect(self) -> psycopg.AsyncConnection[Any]:
        return await psycopg.AsyncConnection.connect(
            self._database_url, connect_timeout=2,
            options="-c statement_timeout=2000 -c lock_timeout=1000",
        )

    async def _ensure_schema(self, cursor: psycopg.AsyncCursor[Any]) -> None:
        # Serialize schema creation and writes across workers without holding a
        # lock during any upstream request.
        await cursor.execute("SELECT pg_advisory_xact_lock(%s)", (_LOCK_ID,))
        await cursor.execute("""
            CREATE TABLE IF NOT EXISTS sleeper_archived_history_v1 (
                league_id TEXT PRIMARY KEY,
                expires_at TIMESTAMPTZ NOT NULL,
                payload BYTEA NOT NULL CHECK (octet_length(payload) <= 2097152)
            )
        """)

    async def get(self, league_id: str) -> bytes | None:
        if self._unavailable:
            return None
        try:
            async with await self._connect() as connection, connection.cursor() as cursor:
                # Create the table lazily. Reads also remove expired rows, so
                # old entries are removed even when every requested key misses.
                await self._ensure_schema(cursor)
                await cursor.execute("""
                    DELETE FROM sleeper_archived_history_v1
                    WHERE expires_at <= clock_timestamp()
                """)
                await cursor.execute("""
                    SELECT payload FROM sleeper_archived_history_v1
                    WHERE league_id = %s AND expires_at > clock_timestamp()
                """, (league_id,))
                row = await cursor.fetchone()
                if row is None:
                    return None
                payload = bytes(row[0])
                return payload if len(payload) <= MAX_PAYLOAD_BYTES else None
        except (psycopg.Error, OSError):
            # Never log DSNs, league IDs or payload data.
            self._unavailable = True
            telemetry.cache("history_archive", "read_error")
            logger.warning("Archived history cache read unavailable")
            return None

    async def put(self, league_id: str, payload: bytes) -> None:
        if self._unavailable:
            return
        if len(payload) > MAX_PAYLOAD_BYTES:
            telemetry.cache("history_archive", "oversized")
            return
        try:
            async with await self._connect() as connection, connection.cursor() as cursor:
                await self._ensure_schema(cursor)
                await cursor.execute("""
                    DELETE FROM sleeper_archived_history_v1
                    WHERE expires_at <= clock_timestamp()
                """)
                await cursor.execute("""
                    INSERT INTO sleeper_archived_history_v1 (league_id, expires_at, payload)
                    VALUES (%s, clock_timestamp() + (%s * interval '1 second'), %s)
                    ON CONFLICT (league_id) DO UPDATE
                    SET expires_at = EXCLUDED.expires_at, payload = EXCLUDED.payload
                """, (league_id, TTL_SECONDS, payload))
                await cursor.execute("""
                    DELETE FROM sleeper_archived_history_v1 WHERE league_id IN (
                        SELECT league_id FROM sleeper_archived_history_v1
                        ORDER BY expires_at DESC, league_id DESC OFFSET %s
                    )
                """, (MAX_ROWS,))
            telemetry.cache("history_archive", "write")
        except (psycopg.Error, OSError):
            self._unavailable = True
            telemetry.cache("history_archive", "write_error")
            logger.warning("Archived history cache write unavailable")

    async def purge_expired(self) -> None:
        """Best-effort maintenance, including when no historical reads occur."""
        try:
            async with await self._connect() as connection, connection.cursor() as cursor:
                await self._ensure_schema(cursor)
                await cursor.execute("""
                    DELETE FROM sleeper_archived_history_v1
                    WHERE expires_at <= clock_timestamp()
                """)
        except (psycopg.Error, OSError):
            telemetry.cache("history_archive", "maintenance_error")
            logger.warning("Archived history cache maintenance unavailable")
