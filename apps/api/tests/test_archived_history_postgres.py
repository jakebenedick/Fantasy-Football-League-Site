"""Real SQL integration test against a disposable, explicitly named database."""
import os

import psycopg
import pytest

import app.repositories.archived_history as archive
from app.repositories.archived_history import ArchivedHistoryStore

TEST_DSN = os.getenv("FOURTHDAHN_TEST_DATABASE_URL")


@pytest.mark.skipif(not TEST_DSN, reason="requires disposable PostgreSQL test database")
@pytest.mark.asyncio
async def test_postgres_archive_survives_new_instances_expires_and_evicts(monkeypatch):
    assert TEST_DSN
    # Refuse to modify any database other than the dedicated test database.
    async with await psycopg.AsyncConnection.connect(TEST_DSN) as connection, connection.cursor() as cursor:
        await cursor.execute("SELECT current_database()")
        assert (await cursor.fetchone())[0] == "fourthdahn_cache_test"
        await cursor.execute("DROP TABLE IF EXISTS sleeper_archived_history_v1")
    monkeypatch.setattr(archive, "MAX_ROWS", 2)
    first = ArchivedHistoryStore(TEST_DSN)
    assert await first.get("a") is None
    await first.put("a", b"payload")
    assert await ArchivedHistoryStore(TEST_DSN).get("a") == b"payload"
    await first.put("b", b"b")
    await first.put("c", b"c")
    assert await first.get("a") is None
    assert await first.get("b") == b"b"
    assert await first.get("c") == b"c"
    await first.put("oversized", b"x" * (archive.MAX_PAYLOAD_BYTES + 1))
    assert await first.get("oversized") is None

    async with await psycopg.AsyncConnection.connect(TEST_DSN) as connection, connection.cursor() as cursor:
        await cursor.execute("""
            UPDATE sleeper_archived_history_v1
            SET expires_at = clock_timestamp() - interval '1 second'
            WHERE league_id = 'b'
        """)
    await first.purge_expired()
    assert await first.get("b") is None
    async with await psycopg.AsyncConnection.connect(TEST_DSN) as connection, connection.cursor() as cursor:
        await cursor.execute("SELECT count(*) FROM sleeper_archived_history_v1")
        assert (await cursor.fetchone())[0] == 1
