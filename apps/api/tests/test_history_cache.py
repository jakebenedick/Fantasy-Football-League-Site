import asyncio

import pytest

import app.services.history_repository as history
from app.services.history_repository import LeagueHistoryRepository, LeagueHistorySnapshot


@pytest.mark.asyncio
async def test_history_cache_is_bounded_and_releases_completed_locks(monkeypatch) -> None:
    history.clear_history_cache()
    monkeypatch.setattr(history, "_CACHE_MAX_ENTRIES", 2)
    calls = []

    async def compile_snapshot(self, league_id):
        calls.append(league_id)
        return LeagueHistorySnapshot(league_id, [], {})

    monkeypatch.setattr(LeagueHistoryRepository, "_compile", compile_snapshot)
    repo = LeagueHistoryRepository(None)
    await repo.load("one")
    await repo.load("two")
    await repo.load("one")
    await repo.load("three")
    assert list(history._cache) == ["one", "three"]
    assert history._locks == {}
    await repo.load("two")
    assert calls == ["one", "two", "three", "two"]
    history.clear_history_cache()


@pytest.mark.asyncio
async def test_history_cache_coalesces_requests_and_cleans_up_on_cancel(monkeypatch) -> None:
    history.clear_history_cache()
    entered = asyncio.Event()
    release = asyncio.Event()
    calls = []

    async def compile_snapshot(self, league_id):
        calls.append(league_id)
        entered.set()
        await release.wait()
        return LeagueHistorySnapshot(league_id, [], {})

    monkeypatch.setattr(LeagueHistoryRepository, "_compile", compile_snapshot)
    repo = LeagueHistoryRepository(None)
    first = asyncio.create_task(repo.load("same"))
    await entered.wait()
    second = asyncio.create_task(repo.load("same"))
    cancelled = asyncio.create_task(repo.load("same"))
    await asyncio.sleep(0)
    cancelled.cancel()
    with pytest.raises(asyncio.CancelledError):
        await cancelled
    release.set()
    assert await first is await second
    assert calls == ["same"]
    assert history._locks == {}
    history.clear_history_cache()


@pytest.mark.asyncio
async def test_history_cache_expiration_reloads_snapshot(monkeypatch) -> None:
    history.clear_history_cache()
    now = [0.0]
    monkeypatch.setattr(history, "monotonic", lambda: now[0])

    async def compile_snapshot(self, league_id):
        return LeagueHistorySnapshot(league_id, [], {})

    monkeypatch.setattr(LeagueHistoryRepository, "_compile", compile_snapshot)
    repo = LeagueHistoryRepository(None)
    original = await repo.load("league")
    now[0] = history._CACHE_TTL_SECONDS - 1
    assert await repo.load("league") is original
    now[0] += 1
    assert await repo.load("league") is not original
    assert history._locks == {}
    history.clear_history_cache()
