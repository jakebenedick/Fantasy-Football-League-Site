"""Keep the fixture-based API test suite independent of live services."""

import socket

import pytest


@pytest.fixture(autouse=True)
def block_external_connections(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject real TCP/UDP connections while allowing asyncio local socket pairs."""

    connect = socket.socket.connect
    connect_ex = socket.socket.connect_ex

    def guarded_connect(sock: socket.socket, address: object) -> None:
        if sock.family in (socket.AF_INET, socket.AF_INET6):
            raise AssertionError("Network access is disabled in API fixture tests")
        connect(sock, address)

    def guarded_connect_ex(sock: socket.socket, address: object) -> int:
        if sock.family in (socket.AF_INET, socket.AF_INET6):
            raise AssertionError("Network access is disabled in API fixture tests")
        return connect_ex(sock, address)

    def blocked_resolution(*args: object, **kwargs: object) -> None:
        raise AssertionError("DNS resolution is disabled in API fixture tests")

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", guarded_connect_ex)
    monkeypatch.setattr(socket, "getaddrinfo", blocked_resolution)
