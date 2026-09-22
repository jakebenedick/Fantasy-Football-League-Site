export type MatchupPlayer = {
  player_id: string;
  player_name: string;
  position: string | null;
  nfl_team: string | null;
  avatar_url: string | null;
  points: number;
  starter: boolean;
  lineup_slot: string | null;
};

export type MatchupTeam = {
  roster_id: number;
  owner_id: string | null;
  manager_name: string;
  team_name: string | null;
  avatar_url: string | null;
  points: number;
  starter_points: number;
  bench_points: number;
  players: MatchupPlayer[];
};

export type MatchupPair = {
  matchup_id: number;
  teams: MatchupTeam[];
  winner_roster_id: number | null;
  margin: number;
};

export type MatchupWeek = {
  league_id: string;
  season: string;
  week: number;
  current_season: string;
  current_week: number;
  available_seasons: string[];
  available_weeks: number[];
  matchups: MatchupPair[];
};
