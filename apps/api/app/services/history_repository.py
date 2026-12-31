import asyncio
import logging
from collections import OrderedDict
from dataclasses import dataclass
from time import monotonic

from pydantic import ValidationError

from app.core.config import get_settings
from app.core.telemetry import telemetry
from app.integrations.sleeper.client import SleeperClient
from app.integrations.sleeper.models import (
    SleeperBracketMatch,
    SleeperDraft,
    SleeperDraftPick,
    SleeperLeague,
    SleeperLeagueMember,
    SleeperMatchup,
    SleeperRoster,
    SleeperTransaction,
)
from app.repositories.archived_history import ArchivedHistoryStore
from app.services.archived_history import ArchivedSeasonDocument
from app.services.draft_results import build_pick_numbers

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class HistorySeasonSnapshot:
    league: SleeperLeague
    rosters: list[SleeperRoster]
    members: list[SleeperLeagueMember]
    transactions: list[SleeperTransaction]
    drafts: list[SleeperDraft]
    draft_picks: list[SleeperDraftPick]
    bracket: list[SleeperBracketMatch]
    weekly_matchups: list[tuple[int, SleeperMatchup]]
    roster_names: dict[int, str]
    owners_by_roster: dict[int, str]
    pick_numbers: dict[tuple[str, int, int], int]


@dataclass(frozen=True)
class LeagueHistorySnapshot:
    root_league_id: str
    seasons: list[HistorySeasonSnapshot]
    pick_numbers: dict[tuple[str, int, int], int]


@dataclass(frozen=True)
class OriginalPlayer:
    owner_id: str
    drafted_season: str
    pick_number: int


_CACHE_TTL_SECONDS = 300
_CACHE_MAX_ENTRIES = 16
_cache: OrderedDict[str, tuple[float, LeagueHistorySnapshot]] = OrderedDict()


@dataclass
class _PendingLoad:
    lock: asyncio.Lock
    users: int = 0


_locks: dict[str, _PendingLoad] = {}


def _cached_snapshot(league_id: str) -> LeagueHistorySnapshot | None:
    now = monotonic()
    for key, (stored_at, _) in list(_cache.items()):
        if now - stored_at >= _CACHE_TTL_SECONDS:
            del _cache[key]
    cached = _cache.get(league_id)
    if cached is None:
        return None
    _cache.move_to_end(league_id)
    return cached[1]


class LeagueHistoryRepository:
    """Canonical, reusable ingestion of a Sleeper dynasty league's full history."""

    def __init__(self, client: SleeperClient) -> None:
        self._client = client
        settings = get_settings()
        self._archive = (
            ArchivedHistoryStore(settings.database_url)
            if settings.archived_history_cache_enabled and settings.database_url
            else None
        )

    async def load(self, league_id: str) -> LeagueHistorySnapshot:
        cached = _cached_snapshot(league_id)
        if cached is not None:
            telemetry.cache("history_memory", "hit")
            return cached
        pending = _locks.setdefault(league_id, _PendingLoad(asyncio.Lock()))
        pending.users += 1
        try:
            async with pending.lock:
                cached = _cached_snapshot(league_id)
                if cached is not None:
                    telemetry.cache("history_memory", "coalesced")
                    return cached
                telemetry.cache("history_memory", "miss")
                snapshot = await self._compile(league_id)
                _cache[league_id] = (monotonic(), snapshot)
                _cache.move_to_end(league_id)
                while len(_cache) > _CACHE_MAX_ENTRIES:
                    _cache.popitem(last=False)
                return snapshot
        finally:
            pending.users -= 1
            if pending.users == 0:
                del _locks[league_id]

    async def _compile(self, league_id: str) -> LeagueHistorySnapshot:
        seasons: list[HistorySeasonSnapshot] = []
        current_id: str | None = league_id
        seen: set[str] = set()
        for _ in range(10):
            if not current_id or current_id in seen:
                break
            seen.add(current_id)
            # Root seasons remain governed by the five-minute in-memory
            # cache. Only linked, confirmed completed seasons are archived.
            season = await self._load_season(current_id, archived=bool(seasons))
            seasons.append(season)
            current_id = season.league.previous_league_id
        dynasty_pick_numbers = {
            key: value for season in seasons for key, value in season.pick_numbers.items()
        }
        return LeagueHistorySnapshot(
            root_league_id=league_id,
            seasons=seasons,
            pick_numbers=dynasty_pick_numbers,
        )

    async def _load_season(self, league_id: str, *, archived: bool) -> HistorySeasonSnapshot:
        if archived and self._archive is not None:
            payload = await self._archive.get(league_id)
            if payload is not None:
                try:
                    document = ArchivedSeasonDocument.model_validate_json(payload)
                    if document.league.league_id == league_id and document.league.status == "complete":
                        telemetry.cache("history_archive", "hit")
                        return HistorySeasonSnapshot(
                            league=document.league,
                            rosters=document.rosters,
                            members=document.members,
                            transactions=document.transactions,
                            drafts=document.drafts,
                            draft_picks=document.draft_picks,
                            bracket=document.bracket,
                            weekly_matchups=document.weekly_matchups,
                            roster_names=document.roster_names,
                            owners_by_roster=document.owners_by_roster,
                            pick_numbers={
                                (season, round_number, roster): number
                                for season, round_number, roster, number in document.pick_number_rows
                            },
                        )
                except ValidationError:
                    logger.warning("Archived history cache document invalid")
                telemetry.cache("history_archive", "invalid")
            else:
                telemetry.cache("history_archive", "miss")
        season = await self._compile_season(league_id)
        if archived and self._archive is not None and season.league.status == "complete":
            document = ArchivedSeasonDocument(
                league=season.league,
                rosters=season.rosters,
                members=[
                    member.model_copy(update={"metadata": {"team_name": member.metadata.get("team_name")}})
                    for member in season.members
                ],
                transactions=season.transactions,
                drafts=season.drafts,
                draft_picks=season.draft_picks,
                bracket=season.bracket,
                weekly_matchups=season.weekly_matchups,
                roster_names=season.roster_names,
                owners_by_roster=season.owners_by_roster,
                pick_number_rows=[
                    (*key, number) for key, number in season.pick_numbers.items()
                ],
            )
            await self._archive.put(league_id, document.model_dump_json(by_alias=True).encode())
        return season

    async def _compile_season(self, current_id: str) -> HistorySeasonSnapshot:
        league = await self._client.get_league(current_id)
        (
            rosters,
            members,
            transaction_batches,
            matchup_batches,
            drafts,
            bracket,
        ) = await asyncio.gather(
            self._client.get_rosters(current_id),
            self._client.get_members(current_id),
            asyncio.gather(
                *(self._client.get_transactions(current_id, week) for week in range(1, 19))
            ),
            asyncio.gather(
                *(self._client.get_matchups(current_id, week) for week in range(1, 19))
            ),
            self._client.get_drafts(current_id),
            self._client.get_winners_bracket(current_id),
        )
        member_names = {member.user_id: member.display_name for member in members}
        roster_names = {
            roster.roster_id: member_names.get(
                roster.owner_id or "", f"Team {roster.roster_id}"
            )
            for roster in rosters
        }
        transactions_by_id = {
            transaction.transaction_id: transaction
            for batch in transaction_batches
            for transaction in batch
        }
        completed_drafts = [draft for draft in drafts if draft.status == "complete"]
        draft_results = await asyncio.gather(
            *(self._client.get_draft_picks(draft.draft_id) for draft in completed_drafts)
        )
        return HistorySeasonSnapshot(
            league=league,
            rosters=rosters,
            members=members,
            transactions=list(transactions_by_id.values()),
            drafts=drafts,
            draft_picks=[pick for result in draft_results for pick in result],
            bracket=bracket,
            weekly_matchups=[
                (week, matchup)
                for week, matchups in enumerate(matchup_batches, start=1)
                for matchup in matchups
            ],
            roster_names=roster_names,
            owners_by_roster={
                roster.roster_id: roster.owner_id for roster in rosters if roster.owner_id
            },
            pick_numbers=build_pick_numbers(
                completed_drafts,
                list(draft_results),
                {
                    roster.owner_id: roster.roster_id
                    for roster in rosters
                    if roster.owner_id
                },
            ),
        )

    def original_players(self, snapshot: LeagueHistorySnapshot) -> dict[str, OriginalPlayer]:
        drafted: dict[str, OriginalPlayer] = {}
        for season in reversed(snapshot.seasons):
            for pick in season.draft_picks:
                owner_id = season.owners_by_roster.get(pick.roster_id)
                if owner_id:
                    drafted[pick.player_id] = OriginalPlayer(
                        owner_id=owner_id,
                        drafted_season=season.league.season,
                        pick_number=pick.pick_no,
                    )
        departed: set[str] = set()
        for season in reversed(snapshot.seasons):
            for transaction in season.transactions:
                for player_id, source_roster_id in (transaction.drops or {}).items():
                    original = drafted.get(player_id)
                    if not original:
                        continue
                    source_owner = season.owners_by_roster.get(source_roster_id)
                    destination_roster_id = (transaction.adds or {}).get(player_id)
                    destination_owner = (
                        season.owners_by_roster.get(destination_roster_id)
                        if destination_roster_id is not None
                        else None
                    )
                    if source_owner == original.owner_id and destination_owner != original.owner_id:
                        departed.add(player_id)
        return {
            player_id: original
            for player_id, original in drafted.items()
            if player_id not in departed
        }


def clear_history_cache() -> None:
    _cache.clear()

