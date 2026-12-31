"""Process-local admission controls for API traffic.

The production platform must enforce distributed limits when replicas are added.
Do not trust caller-supplied forwarding headers as client identifiers.
"""

from collections import deque
from collections.abc import Callable
from time import monotonic

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.telemetry import telemetry


class ApiRequestLimits:
    def __init__(
        self,
        app: ASGIApp,
        *,
        global_per_minute: int,
        peer_per_minute: int,
        max_inflight: int,
        max_heavy_inflight: int,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        self.app = app
        self.global_per_minute = global_per_minute
        self.peer_per_minute = peer_per_minute
        self.max_inflight = max_inflight
        self.max_heavy_inflight = max_heavy_inflight
        self.clock = clock
        self._requests: deque[tuple[float, str]] = deque()
        self._peer_counts: dict[str, int] = {}
        self._inflight = 0
        self._heavy_inflight = 0

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "")
        if scope["type"] != "http" or not path.startswith("/api/v1/sleeper/"):
            await self.app(scope, receive, send)
            return
        if scope.get("method") == "OPTIONS":
            await self.app(scope, receive, send)
            return

        # ASGI peer identity is resolved by the server, not arbitrary request headers.
        client = scope.get("client")
        peer = client[0] if client else "unknown"
        now = self.clock()
        while self._requests and now - self._requests[0][0] >= 60:
            _, expired_peer = self._requests.popleft()
            remaining = self._peer_counts[expired_peer] - 1
            if remaining:
                self._peer_counts[expired_peer] = remaining
            else:
                del self._peer_counts[expired_peer]

        heavy = "/leagues/" in path
        # Admission is atomic within a single asyncio event loop: no await occurs
        # between checking and reserving capacity.
        if (
            len(self._requests) >= self.global_per_minute
            or self._peer_counts.get(peer, 0) >= self.peer_per_minute
        ):
            telemetry.admission("rate_limited")
            response = JSONResponse(
                {"detail": "Too many requests. Please retry shortly."},
                status_code=429,
                headers={"Retry-After": "60", "Cache-Control": "no-store"},
            )
            await response(scope, receive, send)
            return
        if self._inflight >= self.max_inflight or (
            heavy and self._heavy_inflight >= self.max_heavy_inflight
        ):
            telemetry.admission("capacity")
            response = JSONResponse(
                {"detail": "Analysis capacity is busy. Please retry shortly."},
                status_code=503,
                headers={"Retry-After": "5", "Cache-Control": "no-store"},
            )
            await response(scope, receive, send)
            return

        self._requests.append((now, peer))
        self._peer_counts[peer] = self._peer_counts.get(peer, 0) + 1
        self._inflight += 1
        if heavy:
            self._heavy_inflight += 1
        try:
            await self.app(scope, receive, send)
        finally:
            self._inflight -= 1
            if heavy:
                self._heavy_inflight -= 1
