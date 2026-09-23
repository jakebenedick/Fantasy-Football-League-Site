ALTER TABLE league_data.player_week
    ADD COLUMN position TEXT;

CREATE INDEX player_week_replacement_idx
    ON league_data.player_week (season_id, week, position, starter);
