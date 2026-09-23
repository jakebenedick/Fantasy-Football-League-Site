from app.core.config import Settings
from app.database import discover_migrations
from app.integrations.sleeper.models import SleeperTransaction


def test_migrations_are_ordered_and_include_phase_zero_foundation() -> None:
    migrations = discover_migrations()

    assert [migration.version for migration in migrations] == [
        "0001",
        "0002",
        "0003",
        "0004",
        "0005",
        "0006",
    ]
    assert all(len(migration.checksum) == 64 for migration in migrations)
    foundation = migrations[1].sql
    assert "CREATE SCHEMA IF NOT EXISTS league_data" in foundation
    assert "CREATE SCHEMA IF NOT EXISTS ingest" in foundation
    assert "league_data.ownership_observation" in foundation
    assert "league_data.event_revision" in foundation
    assert "league_data.asset_leg" in foundation
    assert "ingest.coverage" in foundation


def test_co_manager_persistence_is_disabled_and_allowlisted_by_default() -> None:
    settings = Settings(_env_file=None)

    assert settings.co_manager_persistence_enabled is False
    assert settings.co_manager_pilot_allowlist == frozenset()
    assert settings.co_manager_history_seasons == 3
    assert settings.co_manager_raw_retention_days == 30


def test_pilot_allowlist_is_trimmed_and_deduplicated() -> None:
    settings = Settings(
        _env_file=None,
        co_manager_pilot_league_ids="league-a, league-b,league-a",
    )

    assert settings.co_manager_pilot_allowlist == frozenset({"league-a", "league-b"})


def test_transaction_model_preserves_attribution_and_faab_fields() -> None:
    transaction = SleeperTransaction.model_validate(
        {
            "type": "trade",
            "transaction_id": "trade-1",
            "status": "complete",
            "roster_ids": [1, 2],
            "consenter_ids": [1, 2],
            "waiver_budget": [{"sender": 1, "receiver": 2, "amount": 17}],
            "created": 1_780_000_000_000,
            "status_updated": 1_780_000_010_000,
        }
    )

    assert transaction.consenter_ids == [1, 2]
    assert transaction.status_updated == 1_780_000_010_000
    assert transaction.waiver_budget[0].amount == 17


def test_transaction_model_normalizes_nullable_legacy_lists() -> None:
    transaction = SleeperTransaction.model_validate(
        {
            "type": "trade",
            "transaction_id": "legacy-trade",
            "status": "complete",
            "roster_ids": None,
            "consenter_ids": None,
            "draft_picks": None,
            "waiver_budget": None,
            "settings": None,
            "created": 1_700_000_000_000,
        }
    )

    assert transaction.roster_ids == []
    assert transaction.consenter_ids == []
    assert transaction.draft_picks == []
    assert transaction.waiver_budget == []
    assert transaction.settings == {}
