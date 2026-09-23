import asyncio
from datetime import UTC, datetime
from typing import Any

from app.core.config import Settings
from app.domain.models import CoManagerImportSummary, CoManagerTradeProfile
from app.integrations.sleeper.client import SleeperClient
from app.integrations.sleeper.models import SleeperTransaction
from app.repositories.co_manager import (
    CoManagerRepository,
    NormalizedAssetLeg,
    NormalizedPlayerReference,
    NormalizedPlayerWeek,
    NormalizedRoster,
    NormalizedSeason,
    NormalizedTrade,
    semantic_hash,
)


class CoManagerUnavailableError(RuntimeError):
    pass


class CoManagerNotAllowedError(RuntimeError):
    pass


class CoManagerIngestionService:
    def __init__(self, client: SleeperClient, settings: Settings) -> None:
        self._client = client
        self._settings = settings

    def _repository(self) -> CoManagerRepository:
        if not self._settings.database_url:
            raise CoManagerUnavailableError("Co-manager database is not configured")
        return CoManagerRepository(self._settings.database_url)

    def _authorize(self, league_id: str) -> None:
        if not self._settings.co_manager_persistence_enabled:
            raise CoManagerNotAllowedError("Co-manager persistence is disabled")
        if league_id not in self._settings.co_manager_pilot_allowlist:
            raise CoManagerNotAllowedError("League is not enrolled in the co-manager pilot")

    async def import_league(self, league_id: str) -> CoManagerImportSummary:
        self._authorize(league_id)
        seasons: list[NormalizedSeason] = []
        visited: set[str] = set()
        current_id: str | None = league_id
        while current_id and len(seasons) < self._settings.co_manager_history_seasons:
            if current_id in visited:
                raise CoManagerUnavailableError("Sleeper league history contains a cycle")
            visited.add(current_id)
            league = await self._client.get_league(current_id)
            transaction_batches, matchup_batches, rosters = await asyncio.gather(
                asyncio.gather(
                    *(self._client.get_transactions(current_id, week) for week in range(19))
                ),
                asyncio.gather(
                    *(self._client.get_matchups(current_id, week) for week in range(1, 19))
                ),
                self._client.get_rosters(current_id),
            )
            transactions_by_id = {
                transaction.transaction_id: (week, transaction)
                for week, batch in enumerate(transaction_batches)
                for transaction in batch
                if transaction.type in {"trade", "waiver", "free_agent"}
                and transaction.status == "complete"
            }
            scored_matchup_weeks = [
                (week, batch)
                for week, batch in enumerate(matchup_batches, start=1)
                if any(
                    matchup.points != 0
                    or any((points or 0) != 0 for points in matchup.players_points.values())
                    for matchup in batch
                )
            ]
            matchup_player_ids = {
                player_id
                for _week, batch in scored_matchup_weeks
                for matchup in batch
                for player_id in set(matchup.players) | set(matchup.starters)
                if player_id and player_id != "0"
            }
            transaction_player_ids = {
                player_id
                for _week, transaction in transactions_by_id.values()
                for player_id in set(transaction.adds or {}) | set(transaction.drops or {})
                if player_id and player_id != "0"
            }
            player_catalog = await self._client.get_players(
                matchup_player_ids | transaction_player_ids
            )
            seasons.append(
                NormalizedSeason(
                    league_id=current_id,
                    season=int(league.season),
                    previous_league_id=league.previous_league_id,
                    rosters=[
                        NormalizedRoster(
                            roster_id=roster.roster_id,
                            owner_id=roster.owner_id,
                        )
                        for roster in rosters
                    ],
                    trades=[
                        self._normalize_trade(transaction, week)
                        for week, transaction in transactions_by_id.values()
                    ],
                    players=[
                        NormalizedPlayerReference(
                            player_id=player.player_id,
                            full_name=(
                                player.full_name
                                or " ".join(
                                    part
                                    for part in (player.first_name, player.last_name)
                                    if part
                                )
                                or None
                            ),
                            position=player.position,
                        )
                        for player in player_catalog.values()
                    ],
                    player_weeks=[
                        NormalizedPlayerWeek(
                            week=week,
                            roster_id=matchup.roster_id,
                            player_id=player_id,
                            points=float(matchup.players_points.get(player_id) or 0),
                            starter=player_id in set(matchup.starters),
                            position=(
                                player_catalog[player_id].position
                                if player_id in player_catalog
                                else None
                            ),
                        )
                        for week, batch in scored_matchup_weeks
                        for matchup in batch
                        for player_id in set(matchup.players) | set(matchup.starters)
                        if player_id and player_id != "0"
                    ],
                    coverage=[
                        (f"season:{league.season}:week:{week}", len(batch))
                        for week, batch in enumerate(transaction_batches)
                    ],
                )
            )
            current_id = league.previous_league_id

        return await asyncio.to_thread(
            self._repository().persist_import,
            league_id,
            seasons,
            self._settings.co_manager_raw_retention_days,
        )

    @staticmethod
    def _normalize_trade(transaction: SleeperTransaction, week: int) -> NormalizedTrade:
        source_excerpt: dict[str, Any] = {
            "transaction_id": transaction.transaction_id,
            "type": transaction.type,
            "status": transaction.status,
            "roster_ids": transaction.roster_ids,
            "consenter_ids": transaction.consenter_ids,
            "adds": transaction.adds or {},
            "drops": transaction.drops or {},
            "draft_picks": [pick.model_dump() for pick in transaction.draft_picks],
            "waiver_budget": [transfer.model_dump() for transfer in transaction.waiver_budget],
            "settings": transaction.settings,
            "created": transaction.created,
            "status_updated": transaction.status_updated,
            "week": week,
        }
        legs: list[NormalizedAssetLeg] = []
        adds = transaction.adds or {}
        drops = transaction.drops or {}
        for player_id in sorted(set(adds) | set(drops)):
            source = drops.get(player_id)
            destination = adds.get(player_id)
            legs.append(
                NormalizedAssetLeg(
                    key=f"player:{player_id}:{source}:{destination}",
                    kind="player",
                    player_id=player_id,
                    from_roster_id=source,
                    to_roster_id=destination,
                    resolution_status=(
                        "resolved" if source is not None and destination is not None else "partial"
                    ),
                )
            )
        for index, pick in enumerate(transaction.draft_picks):
            legs.append(
                NormalizedAssetLeg(
                    key=(
                        f"pick:{pick.season}:{pick.round}:{pick.roster_id}:"
                        f"{pick.previous_owner_id}:{pick.owner_id}:{index}"
                    ),
                    kind="pick",
                    pick_season=int(pick.season),
                    pick_round=pick.round,
                    pick_original_roster_id=pick.roster_id,
                    from_roster_id=pick.previous_owner_id,
                    to_roster_id=pick.owner_id,
                )
            )
        for index, transfer in enumerate(transaction.waiver_budget):
            legs.append(
                NormalizedAssetLeg(
                    key=(
                        f"faab:{transfer.sender}:{transfer.receiver}:"
                        f"{transfer.amount}:{index}"
                    ),
                    kind="faab",
                    faab_amount=float(transfer.amount),
                    from_roster_id=transfer.sender,
                    to_roster_id=transfer.receiver,
                )
            )
        waiver_bid = transaction.settings.get("waiver_bid")
        if transaction.type == "waiver" and isinstance(waiver_bid, (int, float)):
            subject_roster = transaction.roster_ids[0] if transaction.roster_ids else None
            if subject_roster is not None and waiver_bid > 0:
                legs.append(
                    NormalizedAssetLeg(
                        key=f"faab-spend:{subject_roster}:{waiver_bid}",
                        kind="faab",
                        faab_amount=float(waiver_bid),
                        from_roster_id=subject_roster,
                    )
                )
        timestamp = transaction.status_updated or transaction.created
        return NormalizedTrade(
            transaction_id=transaction.transaction_id,
            event_type=transaction.type,
            week=week,
            status=transaction.status,
            occurred_at=datetime.fromtimestamp(timestamp / 1000, tz=UTC),
            time_basis=(
                "provider_status_updated"
                if transaction.status_updated is not None
                else "provider_created"
            ),
            roster_ids=transaction.roster_ids,
            legs=legs,
            semantic_hash=semantic_hash(source_excerpt),
            source_excerpt=source_excerpt,
        )


class CoManagerProfileService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def get_profile(self, league_id: str, owner_id: str) -> CoManagerTradeProfile:
        if not self._settings.database_url:
            raise CoManagerUnavailableError("Co-manager database is not configured")
        if league_id not in self._settings.co_manager_pilot_allowlist:
            raise CoManagerNotAllowedError("League is not enrolled in the co-manager pilot")
        repository = CoManagerRepository(self._settings.database_url)
        return await asyncio.to_thread(repository.get_profile, league_id, owner_id)
