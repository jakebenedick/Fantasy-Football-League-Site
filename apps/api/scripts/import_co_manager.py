"""Import one allowlisted Sleeper league into the local co-manager store."""

import argparse
import asyncio

import httpx

from app.core.config import Settings
from app.integrations.sleeper.client import SleeperClient
from app.services.co_manager import CoManagerIngestionService


async def import_league(league_id: str) -> None:
    settings = Settings()
    async with httpx.AsyncClient(
        base_url=settings.sleeper_base_url,
        timeout=settings.sleeper_timeout_seconds,
        headers={"User-Agent": "fourthdahn-co-manager-import/0.1"},
    ) as http:
        summary = await CoManagerIngestionService(
            SleeperClient(http), settings
        ).import_league(league_id)
    print(summary.model_dump_json(indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("league_id")
    arguments = parser.parse_args()
    asyncio.run(import_league(arguments.league_id))
