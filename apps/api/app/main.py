import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.api.co_manager_routes import router as co_manager_router
from app.api.routes import router
from app.core.config import get_settings
from app.database import migrate_database


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    database_url = get_settings().database_url
    if database_url:
        await asyncio.to_thread(migrate_database, database_url)
    yield


app = FastAPI(title="FourthDahn API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_origin_regex=r"^http://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
app.include_router(router)
app.include_router(co_manager_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


static_dir_value = os.environ.get("STATIC_DIR")
static_dir = Path(static_dir_value) if static_dir_value else None
if static_dir is not None and static_dir.is_dir():
    # Registered last so API, health, and docs routes always win. In production
    # FastAPI serves the exported Next.js application without a second runtime.
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="web")
