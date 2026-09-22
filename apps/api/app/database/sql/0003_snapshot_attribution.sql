ALTER TABLE league_data.event_party
    DROP CONSTRAINT event_party_attribution_check;

ALTER TABLE league_data.event_party
    ADD CONSTRAINT event_party_attribution_check
    CHECK (
        attribution_status IN (
            'manager_supported',
            'snapshot_supported',
            'roster_only',
            'uncertain'
        )
    );
