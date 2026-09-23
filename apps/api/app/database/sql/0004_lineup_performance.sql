ALTER TABLE league_data.event_revision
    ADD COLUMN week INTEGER;

ALTER TABLE league_data.event_revision
    ADD CONSTRAINT event_revision_week_check CHECK (week IS NULL OR week BETWEEN 0 AND 18);

CREATE TABLE league_data.player_week (
    season_id UUID NOT NULL REFERENCES league_data.league_season(id) ON DELETE CASCADE,
    roster_season_id UUID NOT NULL REFERENCES league_data.roster_season(id) ON DELETE CASCADE,
    week INTEGER NOT NULL,
    player_id TEXT NOT NULL,
    points NUMERIC(12, 3) NOT NULL DEFAULT 0,
    starter BOOLEAN NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (season_id, roster_season_id, week, player_id),
    CONSTRAINT player_week_week_check CHECK (week BETWEEN 1 AND 18)
);

CREATE INDEX player_week_outcome_idx
    ON league_data.player_week (roster_season_id, player_id, week);
