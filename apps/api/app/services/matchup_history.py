from collections import defaultdict

from app.domain.models import (
    LeagueMatchupPair,
    LeagueMatchupPlayer,
    LeagueMatchupTeam,
    LeagueMatchupWeek,
)
from app.integrations.sleeper.client import SleeperClient, SleeperNotFoundError
from app.integrations.sleeper.models import SleeperMatchup, SleeperPlayer
from app.services.history_repository import HistorySeasonSnapshot, LeagueHistoryRepository


class MatchupHistoryService:
    def __init__(self, client: SleeperClient) -> None:
        self._client = client
        self._history = LeagueHistoryRepository(client)

    async def get_week(
        self,
        league_id: str,
        *,
        season: str | None = None,
        week: int | None = None,
    ) -> LeagueMatchupWeek:
        snapshot = await self._history.load(league_id)
        if not snapshot.seasons:
            raise SleeperNotFoundError("No matchup history was found for this league")

        ordered_seasons = sorted(
            snapshot.seasons, key=lambda item: int(item.league.season), reverse=True
        )
        current = ordered_seasons[0]
        selected = next(
            (item for item in ordered_seasons if item.league.season == season),
            current if season is None else None,
        )
        if selected is None:
            raise SleeperNotFoundError(f"League season '{season}' was not found")

        weeks_with_matchups = sorted(
            {matchup_week for matchup_week, _ in selected.weekly_matchups}
        )
        current_week = max(1, min(18, int(current.league.settings.get("leg") or 1)))
        if week is None:
            selected_week = (
                current_week
                if selected.league.season == current.league.season
                else max(weeks_with_matchups, default=1)
            )
        else:
            selected_week = week

        raw_matchups = [
            matchup
            for matchup_week, matchup in selected.weekly_matchups
            if matchup_week == selected_week
        ]
        player_ids = {
            player_id
            for matchup in raw_matchups
            for player_id in set(matchup.players) | set(matchup.starters)
            if player_id and player_id != "0"
        }
        catalog = await self._client.get_players(player_ids) if player_ids else {}
        pairs = self._build_pairs(selected, raw_matchups, catalog)
        return LeagueMatchupWeek(
            league_id=selected.league.league_id,
            season=selected.league.season,
            week=selected_week,
            current_season=current.league.season,
            current_week=current_week,
            available_seasons=[item.league.season for item in ordered_seasons],
            available_weeks=weeks_with_matchups or list(range(1, 19)),
            matchups=pairs,
        )

    def _build_pairs(
        self,
        season: HistorySeasonSnapshot,
        raw_matchups: list[SleeperMatchup],
        catalog: dict[str, SleeperPlayer],
    ) -> list[LeagueMatchupPair]:
        members_by_id = {member.user_id: member for member in season.members}
        rosters_by_id = {roster.roster_id: roster for roster in season.rosters}
        lineup_slots = [
            slot
            for slot in season.league.roster_positions
            if slot not in {"BN", "TAXI", "IR"}
        ]
        grouped: dict[int, list[SleeperMatchup]] = defaultdict(list)
        unmatched_id = 10_000
        for matchup in raw_matchups:
            if matchup.matchup_id is None:
                grouped[unmatched_id].append(matchup)
                unmatched_id += 1
            else:
                grouped[matchup.matchup_id].append(matchup)

        pairs: list[LeagueMatchupPair] = []
        for matchup_id, matchups in sorted(grouped.items()):
            teams: list[LeagueMatchupTeam] = []
            for matchup in sorted(matchups, key=lambda item: item.roster_id):
                roster = rosters_by_id.get(matchup.roster_id)
                owner_id = roster.owner_id if roster else None
                member = members_by_id.get(owner_id or "")
                starter_slots = {
                    player_id: lineup_slots[index] if index < len(lineup_slots) else None
                    for index, player_id in enumerate(matchup.starters)
                }
                player_ids = list(dict.fromkeys(matchup.players + matchup.starters))
                players: list[LeagueMatchupPlayer] = []
                for player_id in player_ids:
                    if not player_id or player_id == "0":
                        continue
                    player = catalog.get(player_id)
                    players.append(
                        LeagueMatchupPlayer(
                            player_id=player_id,
                            player_name=(
                                player.full_name
                                or " ".join(
                                    filter(None, [player.first_name, player.last_name])
                                )
                                or player_id
                                if player
                                else player_id
                            ),
                            position=player.position if player else None,
                            nfl_team=player.team if player else None,
                            avatar_url=(
                                f"https://sleepercdn.com/content/nfl/players/{player_id}.jpg"
                                if player_id.isdigit()
                                else None
                            ),
                            points=float(matchup.players_points.get(player_id) or 0),
                            starter=player_id in starter_slots,
                            lineup_slot=starter_slots.get(player_id),
                        )
                    )
                starter_points = sum(player.points for player in players if player.starter)
                bench_points = sum(player.points for player in players if not player.starter)
                teams.append(
                    LeagueMatchupTeam(
                        roster_id=matchup.roster_id,
                        owner_id=owner_id,
                        manager_name=(
                            member.display_name if member else f"Team {matchup.roster_id}"
                        ),
                        team_name=member.metadata.get("team_name") if member else None,
                        avatar_url=(
                            f"https://sleepercdn.com/avatars/thumbs/{member.avatar}"
                            if member and member.avatar
                            else None
                        ),
                        points=float(matchup.points),
                        starter_points=starter_points,
                        bench_points=bench_points,
                        players=players,
                    )
                )
            scores = sorted(teams, key=lambda team: team.points, reverse=True)
            winner = (
                scores[0].roster_id
                if len(scores) > 1 and scores[0].points != scores[1].points
                else None
            )
            margin = scores[0].points - scores[1].points if len(scores) > 1 else 0
            pairs.append(
                LeagueMatchupPair(
                    matchup_id=matchup_id,
                    teams=teams,
                    winner_roster_id=winner,
                    margin=round(margin, 2),
                )
            )
        return pairs
