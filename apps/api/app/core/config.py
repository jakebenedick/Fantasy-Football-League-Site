from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    sleeper_base_url: str = "https://api.sleeper.app/v1"
    sleeper_timeout_seconds: float = 10.0
    database_url: str | None = None
    archived_history_cache_enabled: bool = False
    telemetry_enabled: bool = True
    telemetry_interval_seconds: int = Field(default=60, ge=15, le=3600)
    api_global_requests_per_minute: int = Field(default=240, ge=1, le=10000)
    api_peer_requests_per_minute: int = Field(default=120, ge=1, le=10000)
    api_max_inflight: int = Field(default=8, ge=1, le=100)
    api_heavy_max_inflight: int = Field(default=4, ge=1, le=100)
    sleeper_max_connections: int = Field(default=8, ge=1, le=50)


@lru_cache
def get_settings() -> Settings:
    return Settings()

