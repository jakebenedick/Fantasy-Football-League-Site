import asyncio

import httpx
import pytest
from starlette.responses import JSONResponse

from app.api.routes import sleeper_client
from app.core.request_limits import ApiRequestLimits
from app.main import app


def limit_app(inner, **overrides):
    settings = {
        "global_per_minute": 4,
        "peer_per_minute": 2,
        "max_inflight": 2,
        "max_heavy_inflight": 1,
    }
    return ApiRequestLimits(inner, **(settings | overrides))


@pytest.mark.asyncio
async def test_rate_limits_reset_and_ignore_untrusted_forwarding_headers() -> None:
    now = [0.0]

    async def inner(scope, receive, send):
        await JSONResponse({"ok": True})(scope, receive, send)

    limited = limit_app(inner, clock=lambda: now[0])
    path = "/api/v1/sleeper/users/test"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=limited, client=("192.0.2.1", 1)),
        base_url="http://test",
    ) as client:
        assert (await client.get(path)).status_code == 200
        assert (await client.get(path)).status_code == 200
        blocked = await client.get(path, headers={"X-Forwarded-For": "192.0.2.99"})
        assert blocked.status_code == 429
        assert blocked.headers["Retry-After"] == "60"
        assert (await client.get("/health")).status_code == 200
        now[0] = 60
        assert (await client.get(path)).status_code == 200
        assert len(limited._peer_counts) == 1


@pytest.mark.asyncio
async def test_global_limit_applies_across_peers() -> None:
    async def inner(scope, receive, send):
        await JSONResponse({"ok": True})(scope, receive, send)

    limited = limit_app(inner, global_per_minute=2)
    for i in range(3):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=limited, client=(f"192.0.2.{i+1}", 1)),
            base_url="http://test",
        ) as client:
            response = await client.get("/api/v1/sleeper/users/test")
            assert response.status_code == (200 if i < 2 else 429)


@pytest.mark.asyncio
async def test_heavy_limits_release_capacity_after_completion_and_failure() -> None:
    entered = asyncio.Event()
    release = asyncio.Event()

    async def inner(scope, receive, send):
        if scope["path"].endswith("/hold"):
            entered.set()
            await release.wait()
        if scope["path"].endswith("/fail"):
            raise RuntimeError("fixture")
        await JSONResponse({"ok": True})(scope, receive, send)

    limited = limit_app(inner, global_per_minute=20, peer_per_minute=20)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=limited), base_url="http://test"
    ) as client:
        prefix = "/api/v1/sleeper/leagues/test"
        task = asyncio.create_task(client.get(f"{prefix}/hold"))
        await entered.wait()
        denied = await client.get(f"{prefix}/history")
        assert denied.status_code == 503
        assert denied.headers["Retry-After"] == "5"
        assert (await client.get("/api/v1/sleeper/users/test")).status_code == 200
        release.set()
        assert (await task).status_code == 200
        with pytest.raises(RuntimeError):
            await client.get(f"{prefix}/fail")
        assert (await client.get(f"{prefix}/history")).status_code == 200


@pytest.mark.asyncio
async def test_invalid_parameters_and_public_warmup_do_not_reach_provider(monkeypatch) -> None:
    # Any unexpected provider method call fails on this inert object.
    monkeypatch.setitem(app.dependency_overrides, sleeper_client, lambda: object())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        assert (await client.get("/api/v1/sleeper/nfl-statistics/warm")).status_code == 404
        assert (await client.get("/api/v1/sleeper/leagues/bad.id/history")).status_code == 422
        history = "/api/v1/sleeper/leagues/league-1/players/p1/statistics-history"
        response = await client.get(history, params={"start_season": 2025, "end_season": 2020})
        assert response.status_code == 422
        response = await client.get(history, params={"start_season": 1999, "end_season": 2100})
        assert response.status_code == 422
        assert (await client.get("/api/v1/sleeper/leagues/l1/statistics?season=2100")).status_code == 422

        health = await client.get("/health")
        assert health.json() == {"status": "ok"}
