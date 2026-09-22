from types import SimpleNamespace

import pytest

from app.integrations.sleeper.models import (
    SleeperLeague,
    SleeperLeagueMember,
    SleeperMatchup,
    SleeperPlayer,
    SleeperRoster,
)
from app.services.history_repository import HistorySeasonSnapshot, LeagueHistorySnapshot
from app.services.matchup_history import MatchupHistoryService


@pytest.mark.asyncio
async def test_matchup_history_returns_weekly_lineups_and_bench_points() -> None:
    class FakeClient:
        async def get_players(self, player_ids: set[str]):
            return {
                player_id: SleeperPlayer(
                    player_id=player_id,
                    full_name={"p1": "Starter One", "p2": "Bench One", "p3": "Starter Two"}[player_id],
                    position="QB" if player_id != "p2" else "RB",
                    team="BUF",
                )
                for player_id in player_ids
            }

    season = HistorySeasonSnapshot(
        league=SleeperLeague(
            league_id="league-2025",
            name="Example",
            season="2025",
            status="complete",
            total_rosters=2,
            roster_positions=["QB", "BN"],
            settings={"leg": 18},
        ),
        rosters=[
            SleeperRoster(roster_id=1, owner_id="owner-1"),
            SleeperRoster(roster_id=2, owner_id="owner-2"),
        ],
        members=[
            SleeperLeagueMember(user_id="owner-1", display_name="Manager One"),
            SleeperLeagueMember(user_id="owner-2", display_name="Manager Two"),
        ],
        transactions=[],
        drafts=[],
        draft_picks=[],
        bracket=[],
        weekly_matchups=[
            (
                4,
                SleeperMatchup(
                    roster_id=1,
                    matchup_id=1,
                    points=20,
                    players=["p1", "p2"],
                    starters=["p1"],
                    players_points={"p1": 20, "p2": 25},
                ),
            ),
            (
                4,
                SleeperMatchup(
                    roster_id=2,
                    matchup_id=1,
                    points=18,
                    players=["p3"],
                    starters=["p3"],
                    players_points={"p3": 18},
                ),
            ),
        ],
        roster_names={1: "Manager One", 2: "Manager Two"},
        owners_by_roster={1: "owner-1", 2: "owner-2"},
        pick_numbers={},
    )
    service = MatchupHistoryService(FakeClient())

    async def load(_league_id: str):
        return LeagueHistorySnapshot(
            root_league_id="league-2025", seasons=[season], pick_numbers={}
        )

    service._history = SimpleNamespace(load=load)
    result = await service.get_week("league-2025", season="2025", week=4)

    assert result.available_seasons == ["2025"]
    assert result.week == 4
    assert len(result.matchups) == 1
    matchup = result.matchups[0]
    assert matchup.winner_roster_id == 1
    assert matchup.margin == 2
    assert matchup.teams[0].starter_points == 20
    assert matchup.teams[0].bench_points == 25
    assert matchup.teams[0].players[0].lineup_slot == "QB"
