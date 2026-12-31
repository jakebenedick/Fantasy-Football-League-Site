"""Low-cardinality, process-local operational telemetry.

Only fixed operation/outcome labels and aggregate numeric counters are emitted.
No paths, user identifiers, request payloads, headers, or credentials are stored.
"""
import asyncio
import json
import logging
from collections import Counter
from dataclasses import dataclass, field
from threading import Lock
from time import monotonic
from typing import Literal

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("uvicorn.error")

# Explicit route templates, never caller-supplied paths or query strings.
_PREFIX = "/api/v1/sleeper"
_OPERATIONS = {
    f"{_PREFIX}/users/{{username}}": "user_lookup",
    f"{_PREFIX}/users/{{username}}/leagues": "league_list",
    f"{_PREFIX}/users/{{username}}/leagues/{{league_id}}": "league_context",
    f"{_PREFIX}/players/{{player_id}}": "player_lookup",
    f"{_PREFIX}/leagues/{{league_id}}/team-history/{{owner_id}}": "team_history",
    f"{_PREFIX}/leagues/{{league_id}}/pick-history": "pick_history",
    f"{_PREFIX}/leagues/{{league_id}}/history": "league_history",
    f"{_PREFIX}/leagues/{{league_id}}/activity": "league_activity",
    f"{_PREFIX}/leagues/{{league_id}}/matchups": "matchups",
    f"{_PREFIX}/leagues/{{league_id}}/player-history/{{player_id}}": "player_history",
    f"{_PREFIX}/leagues/{{league_id}}/scoring-audit": "statistics",
    f"{_PREFIX}/leagues/{{league_id}}/statistics": "statistics",
    f"{_PREFIX}/leagues/{{league_id}}/players/{{player_id}}/statistics-history": "statistics_history",
}
_BUCKETS_MS = (100, 250, 500, 1000, 2000, 5000, 10000, 30000)
ApiOutcome = Literal["2xx", "3xx", "4xx", "429", "5xx", "cancelled", "other"]
UpstreamOutcome = Literal["ok", "not_found", "rate_limited", "http_error", "network_error",
                          "invalid_json", "cancelled", "unexpected_error"]
CacheName = Literal["history_memory", "history_archive", "player_catalog", "defense_statistics"]
CacheOutcome = Literal["hit", "miss", "coalesced", "invalid", "read_error", "write_error",
                       "maintenance_error", "oversized", "write"]
AdmissionOutcome = Literal["rate_limited", "capacity"]
_CACHE_NAMES = frozenset(("history_memory", "history_archive", "player_catalog", "defense_statistics"))
_CACHE_OUTCOMES = frozenset(("hit", "miss", "coalesced", "invalid", "read_error", "write_error",
                            "maintenance_error", "oversized", "write"))
_UPSTREAM_OUTCOMES = frozenset(("ok", "not_found", "rate_limited", "http_error", "network_error",
                               "invalid_json", "cancelled", "unexpected_error"))


@dataclass
class Timing:
    outcomes: Counter[str] = field(default_factory=Counter)
    latency_buckets: Counter[str] = field(default_factory=Counter)
    total_ms: int = 0
    max_ms: int = 0
    slow_completed: int = 0

    def record(self, outcome: str, elapsed: float) -> None:
        milliseconds = max(0, round(elapsed * 1000))
        bucket = next((str(bound) for bound in _BUCKETS_MS if milliseconds <= bound), "overflow")
        self.outcomes[outcome] += 1
        self.latency_buckets[bucket] += 1
        self.total_ms += milliseconds
        self.max_ms = max(self.max_ms, milliseconds)
        if outcome != "cancelled" and milliseconds > 2000:
            self.slow_completed += 1

    def summary(self) -> dict[str, object]:
        count = sum(self.outcomes.values())
        return {
            "count": count,
            "outcomes": dict(self.outcomes),
            "latency_ms_buckets": dict(self.latency_buckets),
            "total_ms": self.total_ms,
            "max_ms": self.max_ms,
            "slow_completed": self.slow_completed,
        }


class Telemetry:
    def __init__(self) -> None:
        self._lock = Lock()
        self.enabled = True
        self._started = monotonic()
        self._api: dict[str, Timing] = {}
        self._upstream = Timing()
        self._cache: dict[str, Counter[str]] = {}
        self._admission: Counter[str] = Counter()

    def api(self, route_template: str, status: int, elapsed: float, *, cancelled: bool = False) -> None:
        if not self.enabled:
            return
        operation = _OPERATIONS.get(route_template, "unmatched")
        outcome: ApiOutcome
        if cancelled:
            outcome = "cancelled"
        elif status == 429:
            outcome = "429"
        elif 200 <= status < 300:
            outcome = "2xx"
        elif 300 <= status < 400:
            outcome = "3xx"
        elif 400 <= status < 500:
            outcome = "4xx"
        elif 500 <= status < 600:
            outcome = "5xx"
        else:
            outcome = "other"
        with self._lock:
            self._api.setdefault(operation, Timing()).record(outcome, elapsed)

    def upstream(self, outcome: UpstreamOutcome, elapsed: float) -> None:
        if self.enabled and outcome in _UPSTREAM_OUTCOMES:
            with self._lock:
                self._upstream.record(outcome, elapsed)

    def cache(self, name: CacheName, outcome: CacheOutcome) -> None:
        if self.enabled and name in _CACHE_NAMES and outcome in _CACHE_OUTCOMES:
            with self._lock:
                self._cache.setdefault(name, Counter())[outcome] += 1

    def admission(self, outcome: AdmissionOutcome) -> None:
        if self.enabled and outcome in ("rate_limited", "capacity"):
            with self._lock:
                self._admission[outcome] += 1

    def drain(self) -> dict[str, object]:
        """Atomically exchange counters; a request appears in its completion window."""
        with self._lock:
            now = monotonic()
            api, upstream, cache, admission = self._api, self._upstream, self._cache, self._admission
            seconds = round(now - self._started, 3)
            self._started = now
            self._api, self._upstream, self._cache, self._admission = {}, Timing(), {}, Counter()
        outcomes: Counter[str] = Counter()
        for timing in api.values():
            outcomes.update(timing.outcomes)
        total = sum(outcomes.values()) - outcomes["cancelled"]
        slow = sum(timing.slow_completed for timing in api.values())
        upstream_count = sum(upstream.outcomes.values()) - upstream.outcomes["cancelled"]
        upstream_failures = sum(upstream.outcomes[code] for code in (
            "rate_limited", "http_error", "network_error", "invalid_json", "unexpected_error",
        ))
        # Fixed, conservative initial thresholds. Calibrate after staging measurements.
        alerts: list[str] = []
        if total >= 20 and outcomes["5xx"] >= 5 and outcomes["5xx"] / total >= 0.1:
            alerts.append("api_server_errors")
        if total >= 20 and slow / total >= 0.25:
            alerts.append("api_slow_requests")
        if admission["capacity"] >= 5:
            alerts.append("api_capacity")
        if admission["rate_limited"] >= 10:
            alerts.append("api_rate_limited")
        if upstream_count >= 10 and upstream_failures / upstream_count >= 0.2:
            alerts.append("sleeper_failures")
        if any(cache.get("history_archive", Counter())[key] for key in (
            "read_error", "write_error", "maintenance_error", "invalid",
        )):
            alerts.append("archive_cache_degraded")
        return {
            "event": "fourthdahn.telemetry.v1",
            "window_seconds": seconds,
            "api": {key: value.summary() for key, value in api.items()},
            "sleeper": upstream.summary(),
            "cache": {key: dict(value) for key, value in cache.items()},
            "admission": dict(admission),
            "alerts": alerts,
        }

    def emit(self) -> None:
        if self.enabled:
            data = self.drain()
            logger.log(logging.WARNING if data["alerts"] else logging.INFO, json.dumps(data, sort_keys=True))


telemetry = Telemetry()


async def report_telemetry(interval_seconds: int) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        telemetry.emit()


class ApiTelemetryMiddleware:
    """Measure API response completion, including admission failures and exceptions."""

    def __init__(self, app: ASGIApp, *, metrics: Telemetry = telemetry) -> None:
        self.app = app
        self.metrics = metrics

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (not self.metrics.enabled or scope["type"] != "http"
                or not scope.get("path", "").startswith(f"{_PREFIX}/")
                or scope.get("method") == "OPTIONS"):
            await self.app(scope, receive, send)
            return
        started = monotonic()
        status = 500
        cancelled = False

        async def measured_send(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, measured_send)
        except asyncio.CancelledError:
            cancelled = True
            raise
        except Exception:
            status = 500
            raise
        finally:
            route = getattr(scope.get("route"), "path", "")
            self.metrics.api(route, status, monotonic() - started, cancelled=cancelled)
