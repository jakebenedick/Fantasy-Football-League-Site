import asyncio
import json
import logging

import httpx
import pytest
from fastapi import FastAPI

import app.core.request_limits as limits_module
import app.integrations.sleeper.client as sleeper_module
from app.core.request_limits import ApiRequestLimits
from app.core.telemetry import ApiTelemetryMiddleware, Telemetry
from app.integrations.sleeper.client import (
    SleeperClient,
    SleeperNotFoundError,
    SleeperPayloadError,
    SleeperUnavailableError,
)


def test_bounded_labels_and_no_sensitive_values() -> None:
    metrics = Telemetry()
    for i in range(1000):
        metrics.api(f"/api/v1/sleeper/users/private-user-{i}", 422, 0.1)
    metrics.api("/api/v1/sleeper/users/{username}", 200, 0.3)
    metrics.cache("history_memory", "hit")
    summary = metrics.drain()
    assert set(summary["api"]) == {"unmatched", "user_lookup"}
    assert summary["api"]["unmatched"]["count"] == 1000
    assert summary["api"]["user_lookup"]["latency_ms_buckets"] == {"500": 1}
    assert summary["cache"] == {"history_memory": {"hit": 1}}
    assert "private-user" not in json.dumps(summary)
    empty = metrics.drain()
    assert empty["api"] == {}
    assert empty["cache"] == {}
    assert empty["alerts"] == []


def test_alert_thresholds_and_log_severity(caplog) -> None:
    metrics = Telemetry()
    for _ in range(15):
        metrics.api("", 200, 0.1)
    for _ in range(5):
        metrics.api("", 503, 3.0)
        metrics.admission("capacity")
    for _ in range(10):
        metrics.admission("rate_limited")
    for _ in range(8):
        metrics.upstream("ok", 0.2)
    for _ in range(2):
        metrics.upstream("network_error", 1.0)
    metrics.cache("history_archive", "read_error")
    with caplog.at_level(logging.WARNING, logger="uvicorn.error"):
        metrics.emit()
    event = json.loads(caplog.records[-1].message)
    assert caplog.records[-1].levelno == logging.WARNING
    assert set(event["alerts"]) == {
        "api_server_errors", "api_slow_requests", "api_capacity",
        "api_rate_limited", "sleeper_failures", "archive_cache_degraded",
    }
    assert event["api"]["unmatched"]["max_ms"] == 3000
    assert event["sleeper"]["count"] == 10
    assert metrics.drain()["alerts"] == []


def test_small_samples_and_cancelled_requests_do_not_trigger_latency_alert() -> None:
    metrics = Telemetry()
    metrics.api("", 500, 5.1)
    metrics.upstream("network_error", 1.0)
    assert metrics.drain()["alerts"] == []
    for _ in range(20):
        metrics.api("", 200, 0.2)
    for _ in range(20):
        metrics.api("", 500, 60, cancelled=True)
    result = metrics.drain()
    assert result["alerts"] == []
    assert result["api"]["unmatched"]["outcomes"]["cancelled"] == 20


def test_disabled_telemetry_collects_nothing(caplog) -> None:
    metrics = Telemetry()
    metrics.enabled = False
    metrics.api("", 500, 10)
    metrics.admission("capacity")
    metrics.cache("history_archive", "read_error")
    metrics.upstream("network_error", 0.1)
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        metrics.emit()
    assert not caplog.records
    result = metrics.drain()
    assert result["api"] == {}
    assert result["cache"] == {}
    assert result["admission"] == {}
    assert result["sleeper"]["count"] == 0


@pytest.mark.asyncio
async def test_middleware_counts_admission_exception_and_validation_without_ids(monkeypatch) -> None:
    metrics = Telemetry()
    monkeypatch.setattr(limits_module, "telemetry", metrics)
    application = FastAPI()

    @application.get("/api/v1/sleeper/users/{username}")
    async def lookup(username: int):
        if username == 123:
            raise RuntimeError("sensitive error detail")
        return {"ok": True}

    @application.get("/health")
    async def health():
        return {"status": "ok"}

    application.add_middleware(
        ApiRequestLimits, global_per_minute=3, peer_per_minute=3,
        max_inflight=2, max_heavy_inflight=1,
    )
    application.add_middleware(ApiTelemetryMiddleware, metrics=metrics)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=application, raise_app_exceptions=False),
        base_url="http://fixture",
    ) as http:
        assert (await http.get("/api/v1/sleeper/users/1")).status_code == 200
        assert (await http.get("/api/v1/sleeper/users/private-user?secret=private-query")).status_code == 422
        assert (await http.get("/api/v1/sleeper/users/123")).status_code == 500
        assert (await http.get("/api/v1/sleeper/users/2")).status_code == 429
        assert (await http.get("/health")).json() == {"status": "ok"}
    summary = metrics.drain()
    assert summary["api"]["user_lookup"]["outcomes"] == {"2xx": 1, "4xx": 1, "5xx": 1}
    assert summary["api"]["unmatched"]["outcomes"] == {"429": 1}
    assert summary["admission"] == {"rate_limited": 1}
    serialized = json.dumps(summary)
    assert "private-user" not in serialized
    assert "private-query" not in serialized
    assert "sensitive error detail" not in serialized


@pytest.mark.asyncio
async def test_sleeper_http_outcomes_and_player_catalog_cache(monkeypatch) -> None:
    metrics = Telemetry()
    monkeypatch.setattr(sleeper_module, "telemetry", metrics)
    monkeypatch.setattr(sleeper_module, "_player_cache", None)

    def handler(request):
        if request.url.path.endswith("/players/nfl"):
            return httpx.Response(200, json={"123": {"player_id": "123"}})
        if request.url.path.endswith("/missing"):
            return httpx.Response(404)
        if request.url.path.endswith("/rate"):
            return httpx.Response(429)
        if request.url.path.endswith("/error"):
            return httpx.Response(500)
        if request.url.path.endswith("/bad"):
            return httpx.Response(200, content=b"invalid json")
        raise httpx.ReadTimeout("secret upstream URL")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="https://fixture") as http:
        client = SleeperClient(http)
        await client.get_players({"123"})
        await client.get_players({"123"})
        with pytest.raises(SleeperNotFoundError):
            await client.get_user("missing")
        for username in ("rate", "error", "secret-user"):
            with pytest.raises(SleeperUnavailableError):
                await client.get_user(username)
        with pytest.raises(SleeperPayloadError):
            await client.get_user("bad")
    result = metrics.drain()
    assert result["sleeper"]["outcomes"] == {
        "ok": 1, "not_found": 1, "rate_limited": 1, "http_error": 1,
        "network_error": 1, "invalid_json": 1,
    }
    assert result["cache"] == {"player_catalog": {"miss": 1, "hit": 1}}
    assert "secret" not in json.dumps(result)


@pytest.mark.asyncio
async def test_cancelled_request_is_not_reported_as_server_error() -> None:
    metrics = Telemetry()

    async def inner(scope, receive, send):
        raise asyncio.CancelledError

    middleware = ApiTelemetryMiddleware(inner, metrics=metrics)
    with pytest.raises(asyncio.CancelledError):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=middleware), base_url="http://fixture",
        ) as http:
            await http.get("/api/v1/sleeper/users/test")
    assert metrics.drain()["api"]["unmatched"]["outcomes"] == {"cancelled": 1}
