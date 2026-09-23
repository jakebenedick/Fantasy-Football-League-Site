from datetime import datetime

from pydantic import BaseModel, Field


class SourceMetadata(BaseModel):
    provider: str = "sleeper"
    retrieved_at: datetime


class User(BaseModel):
    user_id: str
    username: str
    display_name: str
    avatar: str | None = None


class LeagueSummary(BaseModel):
    league_id: str
    name: str
    season: str
    status: str
    total_rosters: int
    roster_positions: list[str]
    taxi_slots: int = 0
    avatar_url: str | None = None


class FantasyRoster(BaseModel):
    roster_id: int
    owner_id: str | None
    owner_display_name: str | None = None
    team_name: str | None = None
    owner_avatar_url: str | None = None
    players: list[str] = Field(default_factory=list)
    starters: list[str] = Field(default_factory=list)
    taxi: list[str] = Field(default_factory=list)
    reserve: list[str] = Field(default_factory=list)
    settings: dict[str, int | float | None] = Field(default_factory=dict)
    draft_picks: list["DraftPick"] = Field(default_factory=list)


class DraftPick(BaseModel):
    season: str
    round: int
    original_roster_id: int
    original_owner_name: str | None = None
    pick_number: int | None = None
    acquired: bool = False


class SeasonRecord(BaseModel):
    season: str
    wins: int = 0
    losses: int = 0
    ties: int = 0
    points: float = 0
    champion: bool = False


class LeagueHistoryTeam(BaseModel):
    roster_id: int
    owner_id: str | None
    manager_name: str
    team_name: str | None = None
    wins: int = 0
    losses: int = 0
    ties: int = 0
    points: float = 0
    champion: bool = False
    finish_position: int | None = None
    avatar_url: str | None = None


class LeagueHistoryBracketMatch(BaseModel):
    round: int
    match_id: int
    team_1_roster_id: int | None = None
    team_2_roster_id: int | None = None
    winner_roster_id: int | None = None
    loser_roster_id: int | None = None
    placement: int | None = None


class LeagueHistorySeason(BaseModel):
    league_id: str
    season: str
    teams: list[LeagueHistoryTeam] = Field(default_factory=list)
    bracket: list[LeagueHistoryBracketMatch] = Field(default_factory=list)


class LeagueHistory(BaseModel):
    seasons: list[LeagueHistorySeason] = Field(default_factory=list)


class LeagueActivityTeam(BaseModel):
    owner_id: str
    manager_name: str
    avatar_url: str | None = None
    transactions: int = 0
    trades: int = 0
    all_time_points: float = 0
    highest_weekly_score: float | None = None
    highest_weekly_season: str | None = None
    highest_weekly_week: int | None = None
    lowest_weekly_score: float | None = None
    lowest_weekly_season: str | None = None
    lowest_weekly_week: int | None = None


class LeagueActivityTradeSide(BaseModel):
    manager_name: str
    assets_received: list[str] = Field(default_factory=list)


class LeagueActivityTrade(BaseModel):
    transaction_id: str
    season: str
    created_at: datetime
    sides: list[LeagueActivityTradeSide] = Field(default_factory=list)


class LeagueTradePair(BaseModel):
    owner_ids: list[str] = Field(default_factory=list)
    manager_names: list[str] = Field(default_factory=list)
    trades: int = 0
    trade_history: list[LeagueActivityTrade] = Field(default_factory=list)


class LeagueActivity(BaseModel):
    teams: list[LeagueActivityTeam] = Field(default_factory=list)
    trade_pairs: list[LeagueTradePair] = Field(default_factory=list)
    seasons_scanned: list[str] = Field(default_factory=list)


class LeagueMatchupPlayer(BaseModel):
    player_id: str
    player_name: str
    position: str | None = None
    nfl_team: str | None = None
    avatar_url: str | None = None
    points: float = 0
    starter: bool = False
    lineup_slot: str | None = None


class LeagueMatchupTeam(BaseModel):
    roster_id: int
    owner_id: str | None = None
    manager_name: str
    team_name: str | None = None
    avatar_url: str | None = None
    points: float = 0
    starter_points: float = 0
    bench_points: float = 0
    players: list[LeagueMatchupPlayer] = Field(default_factory=list)


class LeagueMatchupPair(BaseModel):
    matchup_id: int
    teams: list[LeagueMatchupTeam] = Field(default_factory=list)
    winner_roster_id: int | None = None
    margin: float = 0


class LeagueMatchupWeek(BaseModel):
    league_id: str
    season: str
    week: int
    current_season: str
    current_week: int
    available_seasons: list[str] = Field(default_factory=list)
    available_weeks: list[int] = Field(default_factory=list)
    matchups: list[LeagueMatchupPair] = Field(default_factory=list)


class TradeSide(BaseModel):
    roster_id: int
    manager_name: str
    player_ids_received: list[str] = Field(default_factory=list)
    draft_picks_received: list[DraftPick] = Field(default_factory=list)


class TradeSummary(BaseModel):
    transaction_id: str
    season: str
    created_at: datetime
    sides: list[TradeSide] = Field(default_factory=list)


class TeamHistory(BaseModel):
    roster_id: int
    owner_id: str | None
    seasons: list[SeasonRecord] = Field(default_factory=list)
    trades_with_selected_user: list[TradeSummary] = Field(default_factory=list)
    player_names: dict[str, str] = Field(default_factory=dict)


class PickTransfer(BaseModel):
    transaction_id: str
    league_season: str
    created_at: datetime
    from_roster_id: int
    from_manager_name: str
    to_roster_id: int
    to_manager_name: str
    trade_sides: list[TradeSide] = Field(default_factory=list)


class PickHistory(BaseModel):
    pick: DraftPick
    current_owner_id: int
    current_owner_name: str
    transfers: list[PickTransfer] = Field(default_factory=list)
    player_names: dict[str, str] = Field(default_factory=dict)


class PlayerMovementSide(BaseModel):
    roster_id: int
    manager_name: str
    assets_received: list[str] = Field(default_factory=list)


class PlayerMovement(BaseModel):
    event_type: str
    league_season: str
    occurred_at: datetime | None = None
    from_manager_name: str | None = None
    to_manager_name: str | None = None
    description: str
    transaction_id: str | None = None
    details: list[str] = Field(default_factory=list)
    sides: list[PlayerMovementSide] = Field(default_factory=list)


class PlayerHistory(BaseModel):
    player_id: str
    player_name: str
    events: list[PlayerMovement] = Field(default_factory=list)


class Player(BaseModel):
    player_id: str
    full_name: str
    first_name: str | None = None
    last_name: str | None = None
    nfl_team: str | None = None
    position: str | None = None
    eligible_positions: list[str] = Field(default_factory=list)
    status: str | None = None
    injury_status: str | None = None
    number: int | None = None
    age: int | None = None
    avatar_url: str | None = None
    is_og: bool = False
    og_drafted_season: str | None = None
    og_pick_number: int | None = None


class ScoringBreakdownItem(BaseModel):
    scoring_key: str
    label: str
    statistic: float
    multiplier: float
    points: float


class StatisticDefinition(BaseModel):
    key: str
    label: str
    category: str
    positions: list[str] = Field(default_factory=list)
    format: str = "number"


class PlayerValueOutlook(BaseModel):
    source: str
    ranking_format: str
    effective_at: str | None = None
    ecr: float
    position_rank: int | None = None
    tier: int | None = None
    best_rank: float | None = None
    worst_rank: float | None = None
    rank_standard_deviation: float | None = None
    rank_delta: float | None = None


class PlayerScoringAudit(BaseModel):
    sleeper_player_id: str
    nflverse_player_id: str | None = None
    player_name: str
    roster_id: int | None = None
    manager_name: str
    position: str | None = None
    avatar_url: str | None = None
    matched: bool = False
    fantasy_points: float = 0
    games: int = 0
    overall_rank: int | None = None
    position_rank: int | None = None
    statistics: dict[str, float] = Field(default_factory=dict)
    value_outlook: PlayerValueOutlook | None = None
    breakdown: list[ScoringBreakdownItem] = Field(default_factory=list)


class LeagueScoringAudit(BaseModel):
    league_id: str
    season: int
    week: int | None = None
    eligible_positions: list[str] = Field(default_factory=list)
    scoring_settings: dict[str, float] = Field(default_factory=dict)
    supported_scoring_keys: list[str] = Field(default_factory=list)
    unsupported_scoring_keys: list[str] = Field(default_factory=list)
    total_players: int = 0
    matched_players: int = 0
    players_with_stats: int = 0
    statistic_catalog: list[StatisticDefinition] = Field(default_factory=list)
    outlook_status: str = "unavailable"
    players: list[PlayerScoringAudit] = Field(default_factory=list)
    source: SourceMetadata


class PlayerTrendPoint(BaseModel):
    season: int
    week: int | None = None
    fantasy_points: float = 0
    games: int = 0
    statistics: dict[str, float] = Field(default_factory=dict)
    breakdown: list[ScoringBreakdownItem] = Field(default_factory=list)


class PlayerTrendHistory(BaseModel):
    league_id: str
    player_id: str
    first_season: int | None = None
    last_season: int | None = None
    seasons_scanned: list[int] = Field(default_factory=list)
    points: list[PlayerTrendPoint] = Field(default_factory=list)
    source: SourceMetadata


class LeagueContext(BaseModel):
    league: LeagueSummary
    selected_user: User
    selected_roster: FantasyRoster | None
    rosters: list[FantasyRoster]
    players: dict[str, Player] = Field(default_factory=dict)
    source: SourceMetadata


class CoManagerImportSummary(BaseModel):
    league_id: str
    seasons_imported: list[int] = Field(default_factory=list)
    completed_trades: int = 0
    completed_transactions: int = 0
    new_event_revisions: int = 0
    ownership_observations: int = 0
    imported_at: datetime


class CoManagerPickFlow(BaseModel):
    season: int
    round: int
    received: int = 0
    sent: int = 0


class CoManagerCounterparty(BaseModel):
    owner_id: str
    trades: int


class CoManagerTradeEvidence(BaseModel):
    event_id: str
    transaction_id: str
    season: int
    occurred_at: datetime | None = None
    attribution_status: str
    player_ids_received: list[str] = Field(default_factory=list)
    player_ids_sent: list[str] = Field(default_factory=list)
    picks_received: list[str] = Field(default_factory=list)
    picks_sent: list[str] = Field(default_factory=list)
    faab_received: float = 0
    faab_sent: float = 0
    counterpart_owner_ids: list[str] = Field(default_factory=list)


class CoManagerTradePlayerOutcome(BaseModel):
    player_id: str
    player_name: str | None = None
    position: str | None = None
    direction: str
    starts: int = 0
    lineup_points: float = 0
    lineup_par: float = 0


class CoManagerTradeOutcome(BaseModel):
    event_id: str
    season: int
    week: int
    occurred_at: datetime | None = None
    counterpart_owner_ids: list[str] = Field(default_factory=list)
    player_outcomes: list[CoManagerTradePlayerOutcome] = Field(default_factory=list)
    picks_received: list[str] = Field(default_factory=list)
    picks_sent: list[str] = Field(default_factory=list)
    faab_received: float = 0
    faab_sent: float = 0
    received_starts: int = 0
    sent_starts: int = 0
    received_lineup_points: float = 0
    sent_lineup_points: float = 0
    received_lineup_par: float = 0
    sent_lineup_par: float = 0
    net_lineup_points: float = 0
    net_lineup_par: float = 0


class CoManagerTransactionEvidence(BaseModel):
    event_id: str
    transaction_id: str
    event_type: str
    season: int
    occurred_at: datetime | None = None
    attribution_status: str
    player_ids_added: list[str] = Field(default_factory=list)
    player_ids_dropped: list[str] = Field(default_factory=list)
    faab_spent: float = 0


class CoManagerAcquisitionOutcome(BaseModel):
    event_id: str
    player_id: str
    player_name: str | None = None
    position: str | None = None
    event_type: str
    season: int
    acquired_week: int
    faab_spent: float = 0
    weeks_rostered: int = 0
    starts: int = 0
    start_rate: float = 0
    started_points: float = 0
    rostered_points: float = 0
    bench_points: float = 0
    started_points_four_weeks: float = 0
    started_points_eight_weeks: float = 0
    points_four_weeks: float = 0
    points_eight_weeks: float = 0
    points_rest_of_season: float = 0
    lineup_par: float = 0
    lineup_par_four_weeks: float = 0
    lineup_par_eight_weeks: float = 0
    average_replacement_points: float = 0
    started_points_per_faab: float | None = None


class CoManagerTradeProfile(BaseModel):
    status: str
    league_id: str
    owner_id: str
    seasons: list[int] = Field(default_factory=list)
    trade_count: int = 0
    players_received: int = 0
    players_sent: int = 0
    picks_received: int = 0
    picks_sent: int = 0
    faab_received: float = 0
    faab_sent: float = 0
    pick_flow: list[CoManagerPickFlow] = Field(default_factory=list)
    counterparties: list[CoManagerCounterparty] = Field(default_factory=list)
    evidence: list[CoManagerTradeEvidence] = Field(default_factory=list)
    trade_outcomes: list[CoManagerTradeOutcome] = Field(default_factory=list)
    transaction_count: int = 0
    waiver_claims: int = 0
    free_agent_moves: int = 0
    players_added: int = 0
    players_dropped: int = 0
    faab_spent: float = 0
    transaction_evidence: list[CoManagerTransactionEvidence] = Field(default_factory=list)
    acquisition_outcomes: list[CoManagerAcquisitionOutcome] = Field(default_factory=list)
    coverage_state: str = "unknown"
    attribution_notice: str
    refreshed_at: datetime | None = None
