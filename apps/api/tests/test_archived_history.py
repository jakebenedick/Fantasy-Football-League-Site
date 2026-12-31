import httpx
import psycopg
import pytest

import app.services.history_repository as history
from app.core.config import Settings
from app.core.telemetry import Telemetry
from app.integrations.sleeper.client import SleeperClient
from app.repositories.archived_history import ArchivedHistoryStore
from app.services.history_repository import LeagueHistoryRepository


class MemoryArchive:
    def __init__(self) -> None:
        self.rows: dict[str, bytes] = {}
        self.reads: list[str] = []
        self.writes: list[str] = []

    async def get(self, league_id):
        self.reads.append(league_id)
        return self.rows.get(league_id)

    async def put(self, league_id, payload):
        self.writes.append(league_id)
        self.rows[league_id] = payload


@pytest.fixture
def archive(monkeypatch):
    history.clear_history_cache()
    store = MemoryArchive()
    store.metrics = Telemetry()
    monkeypatch.setattr(history, "telemetry", store.metrics)
    monkeypatch.setattr(
        history, "get_settings",
        lambda: Settings(archived_history_cache_enabled=True, database_url="fixture"),
    )
    monkeypatch.setattr(history, "ArchivedHistoryStore", lambda _: store)
    yield store
    history.clear_history_cache()


@pytest.fixture
def provider():
    calls: list[str] = []
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        calls.append(path)
        parts = path.split("/")
        league_id = parts[2]
        if parts[1] == "draft":
            return httpx.Response(200, json=[
                {"player_id": "p1", "roster_id": 1, "round": 1, "pick_no": 3,
                 "draft_id": league_id, "draft_slot": 1},
            ])
        if len(parts) == 3:
            return httpx.Response(200, json={
                "league_id": league_id, "name": "Example",
                "season": "2026" if league_id == "current" else "2025",
                "status": "in_season" if league_id == "current" else "complete",
                "total_rosters": 2, "previous_league_id": "previous" if league_id == "current" else None,
            })
        data = {
            "rosters": [{"roster_id": 1, "owner_id": "u1", "players": ["p1"]}],
            "users": [{"user_id": "u1", "display_name": "Manager",
                       "metadata": {"team_name": "Team", "unneeded": "discard"}}],
            "drafts": [{"draft_id": f"d-{league_id}", "season": "2025", "status": "complete"}],
            "winners_bracket": [{"r": 1, "m": 1, "w": 1, "l": 2}],
            "transactions": [],
            "matchups": [{"roster_id": 1, "matchup_id": 1, "points": 20}],
        }
        return httpx.Response(200, json=data[parts[3]])

    return calls, httpx.MockTransport(handler)


@pytest.mark.asyncio
async def test_archive_reuses_completed_season_after_memory_reset(archive, provider):
    calls, transport = provider
    async with httpx.AsyncClient(transport=transport, base_url="https://fixture") as http:
        first = await LeagueHistoryRepository(SleeperClient(http)).load("current")
        assert len(calls) == 84
        assert archive.writes == ["previous"]
        assert archive.reads == ["previous"]
        assert b"unneeded" not in archive.rows["previous"]
        history.clear_history_cache()
        calls.clear()
        second = await LeagueHistoryRepository(SleeperClient(http)).load("current")
    assert len(calls) == 42
    assert all("/previous" not in path and "d-previous" not in path for path in calls)
    assert second.pick_numbers == first.pick_numbers
    assert second.seasons[1].bracket[0].loser == 2
    assert second.seasons[1].weekly_matchups == first.seasons[1].weekly_matchups
    assert second.seasons[1].members[0].metadata == {"team_name": "Team"}
    assert archive.metrics.drain()["cache"] == {
        "history_memory": {"miss": 2}, "history_archive": {"miss": 1, "hit": 1},
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("payload", [b"invalid json", b"{}"])
async def test_invalid_archive_falls_back_to_provider(archive, provider, payload):
    archive.rows["previous"] = payload
    calls, transport = provider
    async with httpx.AsyncClient(transport=transport, base_url="https://fixture") as http:
        snapshot = await LeagueHistoryRepository(SleeperClient(http)).load("current")
    assert len(calls) == 84
    assert len(snapshot.seasons) == 2
    assert archive.writes == ["previous"]


@pytest.mark.asyncio
async def test_disabled_cache_never_opens_storage(monkeypatch, provider):
    monkeypatch.setattr(history, "get_settings", lambda: Settings(
        archived_history_cache_enabled=False, database_url="fixture",
    ))
    monkeypatch.setattr(history, "ArchivedHistoryStore", lambda _: pytest.fail("Archive disabled"))
    history.clear_history_cache()
    calls, transport = provider
    async with httpx.AsyncClient(transport=transport, base_url="https://fixture") as http:
        await LeagueHistoryRepository(SleeperClient(http)).load("current")
    assert len(calls) == 84
    history.clear_history_cache()


@pytest.mark.asyncio
async def test_unavailable_database_is_a_miss_and_skips_additional_io(monkeypatch):
    store = ArchivedHistoryStore("fixture")
    calls = 0

    async def fail():
        nonlocal calls
        calls += 1
        raise psycopg.OperationalError("fixture")

    monkeypatch.setattr(store, "_connect", fail)
    assert await store.get("previous") is None
    await store.put("previous", b"data")
    assert await store.get("another") is None
    assert calls == 1


@pytest.mark.asyncio
async def test_unfinished_linked_season_never_persisted(archive, provider, monkeypatch):
    original = LeagueHistoryRepository._compile_season

    async def compile_season(repo, league_id):
        season = await original(repo, league_id)
        if league_id == "previous":
            season.league.status = "in_season"
        return season

    monkeypatch.setattr(LeagueHistoryRepository, "_compile_season", compile_season)
    _, transport = provider
    async with httpx.AsyncClient(transport=transport, base_url="https://fixture") as http:
        result = await LeagueHistoryRepository(SleeperClient(http)).load("current")
    assert result.seasons[1].league.status == "in_season"
    assert archive.writes == []


@pytest.mark.asyncio
async def test_cache_never_serves_payload_for_another_league(archive, provider):
    calls, transport = provider
    async with httpx.AsyncClient(transport=transport, base_url="https://fixture") as http:
        await LeagueHistoryRepository(SleeperClient(http)).load("current")
        archive.rows["previous"] = archive.rows["previous"].replace(
            b'"league_id":"previous"', b'"league_id":"different"'
        )
        history.clear_history_cache()
        calls.clear()
        result = await LeagueHistoryRepository(SleeperClient(http)).load("current")
    assert len(calls) == 84
    assert result.seasons[1].league.league_id == "previous"
