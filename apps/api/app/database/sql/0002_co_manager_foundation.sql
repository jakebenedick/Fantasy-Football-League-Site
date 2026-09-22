CREATE SCHEMA IF NOT EXISTS league_data;
CREATE SCHEMA IF NOT EXISTS ingest;

CREATE TABLE league_data.league_family (
    id UUID PRIMARY KEY,
    provider TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT league_family_provider_check CHECK (provider <> '')
);

CREATE TABLE league_data.league_season (
    id UUID PRIMARY KEY,
    family_id UUID NOT NULL REFERENCES league_data.league_family(id) ON DELETE CASCADE,
    provider TEXT NOT NULL,
    provider_league_id TEXT NOT NULL,
    season INTEGER NOT NULL,
    previous_provider_league_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (provider, provider_league_id)
);

CREATE INDEX league_season_family_season_idx
    ON league_data.league_season (family_id, season DESC);

CREATE TABLE league_data.manager (
    id UUID PRIMARY KEY,
    provider TEXT NOT NULL,
    provider_user_id TEXT NOT NULL,
    first_observed_at TIMESTAMPTZ NOT NULL,
    last_observed_at TIMESTAMPTZ NOT NULL,
    UNIQUE (provider, provider_user_id),
    CONSTRAINT manager_observation_order_check
        CHECK (last_observed_at >= first_observed_at)
);

CREATE TABLE league_data.roster_season (
    id UUID PRIMARY KEY,
    season_id UUID NOT NULL REFERENCES league_data.league_season(id) ON DELETE CASCADE,
    provider_roster_id INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (season_id, provider_roster_id)
);

CREATE TABLE league_data.ownership_observation (
    id UUID PRIMARY KEY,
    roster_season_id UUID NOT NULL
        REFERENCES league_data.roster_season(id) ON DELETE CASCADE,
    manager_id UUID REFERENCES league_data.manager(id) ON DELETE RESTRICT,
    observed_at TIMESTAMPTZ NOT NULL,
    source_hash TEXT NOT NULL,
    UNIQUE (roster_season_id, observed_at, source_hash)
);

CREATE INDEX ownership_observation_roster_time_idx
    ON league_data.ownership_observation (roster_season_id, observed_at DESC);

CREATE TABLE ingest.import_run (
    id UUID PRIMARY KEY,
    family_id UUID NOT NULL REFERENCES league_data.league_family(id) ON DELETE CASCADE,
    trigger_type TEXT NOT NULL,
    status TEXT NOT NULL,
    code_version TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ,
    error_code TEXT,
    CONSTRAINT import_run_trigger_check
        CHECK (trigger_type IN ('manual', 'scheduled', 'replay')),
    CONSTRAINT import_run_status_check
        CHECK (status IN ('pending', 'running', 'complete', 'partial', 'failed')),
    CONSTRAINT import_run_time_check
        CHECK (finished_at IS NULL OR finished_at >= started_at)
);

CREATE TABLE ingest.coverage (
    id UUID PRIMARY KEY,
    run_id UUID NOT NULL REFERENCES ingest.import_run(id) ON DELETE CASCADE,
    season_id UUID REFERENCES league_data.league_season(id) ON DELETE CASCADE,
    resource TEXT NOT NULL,
    scope_key TEXT NOT NULL,
    state TEXT NOT NULL,
    reason TEXT,
    received_count INTEGER,
    observed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (run_id, resource, scope_key),
    CONSTRAINT coverage_state_check
        CHECK (state IN ('complete_for_scope', 'partial', 'unavailable', 'unknown')),
    CONSTRAINT coverage_count_check
        CHECK (received_count IS NULL OR received_count >= 0)
);

CREATE TABLE league_data.event (
    id UUID PRIMARY KEY,
    season_id UUID NOT NULL REFERENCES league_data.league_season(id) ON DELETE CASCADE,
    provider TEXT NOT NULL,
    provider_event_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (provider, season_id, provider_event_id)
);

CREATE TABLE league_data.event_revision (
    id UUID PRIMARY KEY,
    event_id UUID NOT NULL REFERENCES league_data.event(id) ON DELETE CASCADE,
    revision INTEGER NOT NULL,
    status TEXT NOT NULL,
    occurred_at TIMESTAMPTZ,
    time_basis TEXT NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    semantic_hash TEXT NOT NULL,
    normalizer_version TEXT NOT NULL,
    supersedes_revision_id UUID REFERENCES league_data.event_revision(id) ON DELETE RESTRICT,
    UNIQUE (event_id, revision),
    UNIQUE (event_id, semantic_hash),
    CONSTRAINT event_revision_number_check CHECK (revision > 0),
    CONSTRAINT event_revision_time_check CHECK (observed_at >= first_seen_at),
    CONSTRAINT event_revision_basis_check
        CHECK (time_basis IN ('provider_created', 'provider_status_updated', 'observed', 'unknown'))
);

CREATE INDEX event_revision_event_time_idx
    ON league_data.event_revision (event_id, occurred_at DESC);

CREATE TABLE ingest.event_source (
    id UUID PRIMARY KEY,
    revision_id UUID NOT NULL REFERENCES league_data.event_revision(id) ON DELETE CASCADE,
    run_id UUID NOT NULL REFERENCES ingest.import_run(id) ON DELETE CASCADE,
    resource TEXT NOT NULL,
    source_pointer TEXT,
    retained_excerpt JSONB,
    observed_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ,
    CONSTRAINT event_source_expiry_check
        CHECK (expires_at IS NULL OR expires_at >= observed_at)
);

CREATE TABLE league_data.event_party (
    revision_id UUID NOT NULL REFERENCES league_data.event_revision(id) ON DELETE CASCADE,
    roster_season_id UUID NOT NULL
        REFERENCES league_data.roster_season(id) ON DELETE CASCADE,
    ownership_observation_id UUID
        REFERENCES league_data.ownership_observation(id) ON DELETE SET NULL,
    attribution_status TEXT NOT NULL,
    PRIMARY KEY (revision_id, roster_season_id),
    CONSTRAINT event_party_attribution_check
        CHECK (attribution_status IN ('manager_supported', 'roster_only', 'uncertain'))
);

CREATE TABLE league_data.asset_leg (
    id UUID PRIMARY KEY,
    revision_id UUID NOT NULL REFERENCES league_data.event_revision(id) ON DELETE CASCADE,
    stable_leg_key TEXT NOT NULL,
    kind TEXT NOT NULL,
    player_id TEXT,
    pick_season INTEGER,
    pick_round INTEGER,
    pick_original_roster_id INTEGER,
    faab_amount NUMERIC(12, 2),
    from_roster_season_id UUID
        REFERENCES league_data.roster_season(id) ON DELETE RESTRICT,
    to_roster_season_id UUID
        REFERENCES league_data.roster_season(id) ON DELETE RESTRICT,
    resolution_status TEXT NOT NULL DEFAULT 'resolved',
    UNIQUE (revision_id, stable_leg_key),
    CONSTRAINT asset_leg_kind_check CHECK (kind IN ('player', 'pick', 'faab')),
    CONSTRAINT asset_leg_resolution_check
        CHECK (resolution_status IN ('resolved', 'partial', 'unresolved')),
    CONSTRAINT asset_leg_identity_check CHECK (
        (kind = 'player' AND player_id IS NOT NULL
            AND pick_season IS NULL AND pick_round IS NULL AND faab_amount IS NULL)
        OR
        (kind = 'pick' AND player_id IS NULL
            AND pick_season IS NOT NULL AND pick_round IS NOT NULL AND faab_amount IS NULL)
        OR
        (kind = 'faab' AND player_id IS NULL
            AND pick_season IS NULL AND pick_round IS NULL AND faab_amount IS NOT NULL)
    ),
    CONSTRAINT asset_leg_endpoint_check
        CHECK (from_roster_season_id IS NOT NULL OR to_roster_season_id IS NOT NULL),
    CONSTRAINT asset_leg_pick_round_check
        CHECK (pick_round IS NULL OR pick_round > 0),
    CONSTRAINT asset_leg_faab_check
        CHECK (faab_amount IS NULL OR faab_amount >= 0)
);

CREATE INDEX asset_leg_revision_kind_idx
    ON league_data.asset_leg (revision_id, kind);

CREATE TABLE ingest.job (
    id UUID PRIMARY KEY,
    kind TEXT NOT NULL,
    family_id UUID NOT NULL REFERENCES league_data.league_family(id) ON DELETE CASCADE,
    dedupe_key TEXT NOT NULL,
    state TEXT NOT NULL,
    attempt INTEGER NOT NULL DEFAULT 0,
    due_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    lease_until TIMESTAMPTZ,
    last_error_code TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (kind, dedupe_key),
    CONSTRAINT job_state_check
        CHECK (state IN ('pending', 'running', 'complete', 'failed', 'cancelled')),
    CONSTRAINT job_attempt_check CHECK (attempt >= 0)
);

CREATE INDEX job_claim_idx ON ingest.job (state, due_at, lease_until);
