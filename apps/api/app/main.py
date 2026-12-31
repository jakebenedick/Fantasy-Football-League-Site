import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.core.config import get_settings
from app.core.request_limits import ApiRequestLimits
from app.core.telemetry import ApiTelemetryMiddleware, report_telemetry, telemetry
from app.repositories.archived_history import ArchivedHistoryStore

settings = get_settings()
telemetry.enabled = settings.telemetry_enabled


async def _maintain_archive(database_url: str) -> None:
    while True:
        await ArchivedHistoryStore(database_url).purge_expired()
        await asyncio.sleep(3600)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    maintenance = (
        asyncio.create_task(_maintain_archive(settings.database_url))
        if settings.archived_history_cache_enabled and settings.database_url
        else None
    )
    reporting = (
        asyncio.create_task(report_telemetry(settings.telemetry_interval_seconds))
        if settings.telemetry_enabled else None
    )
    try:
        yield
    finally:
        if reporting is not None:
            reporting.cancel()
            with suppress(asyncio.CancelledError):
                await reporting
            telemetry.emit()
        if maintenance is not None:
            maintenance.cancel()
            with suppress(asyncio.CancelledError):
                await maintenance


app = FastAPI(title="FourthDahn API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    ApiRequestLimits,
    global_per_minute=settings.api_global_requests_per_minute,
    peer_per_minute=settings.api_peer_requests_per_minute,
    max_inflight=settings.api_max_inflight,
    max_heavy_inflight=settings.api_heavy_max_inflight,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_origin_regex=r"^http://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_methods=["GET"],
    allow_headers=["*"],
)
app.add_middleware(ApiTelemetryMiddleware)
app.include_router(router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


static_dir_value = os.environ.get("STATIC_DIR")
static_dir = Path(static_dir_value) if static_dir_value else None
if static_dir is not None and static_dir.is_dir():
    # Registered last so API, health, and docs routes always win. In production
    # FastAPI serves the exported Next.js application without a second runtime.
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="web")

