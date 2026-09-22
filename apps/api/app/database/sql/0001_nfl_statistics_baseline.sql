CREATE TABLE IF NOT EXISTS nfl_stats_season_imports (
    season INTEGER PRIMARY KEY,
    row_count INTEGER NOT NULL,
    source_url TEXT NOT NULL,
    imported_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS nfl_player_weekly_stats (
    id BIGSERIAL PRIMARY KEY,
    season INTEGER NOT NULL,
    week INTEGER NOT NULL,
    season_type TEXT NOT NULL,
    player_id TEXT NOT NULL,
    game_id TEXT NOT NULL DEFAULT '',
    position TEXT,
    statistics JSONB NOT NULL
);

CREATE INDEX IF NOT EXISTS nfl_player_weekly_stats_lookup_idx
    ON nfl_player_weekly_stats (player_id, season, week);

CREATE INDEX IF NOT EXISTS nfl_player_weekly_stats_season_idx
    ON nfl_player_weekly_stats (season);
