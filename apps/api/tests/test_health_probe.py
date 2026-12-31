from types import SimpleNamespace
from unittest.mock import MagicMock
from urllib.error import URLError

import pytest

from app.ops import health_probe


@pytest.mark.parametrize("url", [
    "", "http://example.com/health", "https://user:pass@example.com/health",
    "https://example.com/health?token=secret", "https://example.com/health#fragment",
    "https://example.com/api/health", "https://example.com:8080/health",
    "https://example.com/health\n", "https://example.com:bad/health",
])
def test_rejects_unsafe_or_wrong_health_targets(url):
    assert not health_probe.valid_health_url(url)


def test_success_and_retries_are_bounded(monkeypatch):
    response = MagicMock()
    response.__enter__.return_value = response
    response.status = 200
    response.read.return_value = b'{"status":"ok"}'
    opener = SimpleNamespace(open=MagicMock(side_effect=[URLError("fixture"), response]))
    monkeypatch.setattr(health_probe, "build_opener", lambda _: opener)
    sleeps = []
    assert health_probe.check_health("https://example.com/health", sleep=sleeps.append)
    assert opener.open.call_count == 2
    assert sleeps == [3]
    response.read.assert_called_once_with(health_probe.MAX_BODY_BYTES + 1)


@pytest.mark.parametrize("status,body", [
    (200, b'{"status":"other"}'), (200, b"html"), (503, b'{"status":"ok"}'),
    (200, b'{"status":"ok"}' + b" " * 512),
])
def test_unhealthy_or_oversized_response_fails(monkeypatch, status, body):
    response = MagicMock()
    response.__enter__.return_value = response
    response.status = status
    response.read.return_value = body
    opener = SimpleNamespace(open=MagicMock(return_value=response))
    monkeypatch.setattr(health_probe, "build_opener", lambda _: opener)
    assert not health_probe.check_health("https://example.com/health", sleep=lambda _: None)
    assert opener.open.call_count == health_probe.ATTEMPTS


def test_no_redirect_and_invalid_config_exit(monkeypatch, capsys):
    assert health_probe.NoRedirect().redirect_request(None, None, 302, "", {}, "https://other") is None
    monkeypatch.setenv("FOURTHDAHN_HEALTH_URL", "https://private-user:token@example.com/health")
    assert health_probe.main() == 1
    assert "private-user" not in capsys.readouterr().out
