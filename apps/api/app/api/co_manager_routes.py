from collections.abc import AsyncIterator
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException

from app.core.config import Settings, get_settings
from app.domain.models import CoManagerImportSummary, CoManagerTradeProfile
from app.integrations.sleeper.client import (
    SleeperClient,
    SleeperNotFoundError,
    SleeperPayloadError,
    SleeperUnavailableError,
)
from app.services.co_manager import (
    CoManagerIngestionService,
    CoManagerNotAllowedError,
    CoManagerProfileService,
    CoManagerUnavailableError,
)

router = APIRouter(prefix="/api/v1/co-manager", tags=["co-manager"])


async def sleeper_client(
    settings: Annotated[Settings, Depends(get_settings)],
) -> AsyncIterator[SleeperClient]:
    async with httpx.AsyncClient(
        base_url=settings.sleeper_base_url,
        timeout=settings.sleeper_timeout_seconds,
        headers={"User-Agent": "fourthdahn-co-manager/0.1"},
    ) as http:
        yield SleeperClient(http)


Client = Annotated[SleeperClient, Depends(sleeper_client)]
ConfiguredSettings = Annotated[Settings, Depends(get_settings)]


def _co_manager_error(exc: Exception) -> HTTPException:
    if isinstance(exc, CoManagerNotAllowedError):
        return HTTPException(404, str(exc))
    if isinstance(exc, SleeperNotFoundError):
        return HTTPException(404, str(exc))
    if isinstance(exc, (SleeperPayloadError, SleeperUnavailableError)):
        return HTTPException(503, "Sleeper is temporarily unavailable")
    return HTTPException(503, str(exc))


@router.post(
    "/leagues/{league_id}/import",
    response_model=CoManagerImportSummary,
)
async def import_league(
    league_id: str,
    client: Client,
    settings: ConfiguredSettings,
) -> CoManagerImportSummary:
    try:
        return await CoManagerIngestionService(client, settings).import_league(league_id)
    except (
        CoManagerNotAllowedError,
        CoManagerUnavailableError,
        SleeperNotFoundError,
        SleeperPayloadError,
        SleeperUnavailableError,
    ) as exc:
        raise _co_manager_error(exc) from exc


@router.get(
    "/leagues/{league_id}/managers/{owner_id}/trade-profile",
    response_model=CoManagerTradeProfile,
)
async def get_trade_profile(
    league_id: str,
    owner_id: str,
    settings: ConfiguredSettings,
) -> CoManagerTradeProfile:
    try:
        return await CoManagerProfileService(settings).get_profile(league_id, owner_id)
    except (CoManagerNotAllowedError, CoManagerUnavailableError) as exc:
        raise _co_manager_error(exc) from exc
