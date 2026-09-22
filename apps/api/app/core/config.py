from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    sleeper_base_url: str = "https://api.sleeper.app/v1"
    sleeper_timeout_seconds: float = 10.0
    database_url: str | None = None
    co_manager_persistence_enabled: bool = False
    co_manager_pilot_league_ids: str = ""
    co_manager_history_seasons: int = 3
    co_manager_raw_retention_days: int = 30

    @property
    def co_manager_pilot_allowlist(self) -> frozenset[str]:
        return frozenset(
            league_id.strip()
            for league_id in self.co_manager_pilot_league_ids.split(",")
            if league_id.strip()
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
