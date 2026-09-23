CREATE TABLE league_data.player_reference (
    provider TEXT NOT NULL,
    player_id TEXT NOT NULL,
    full_name TEXT,
    position TEXT,
    observed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (provider, player_id)
);
