"""Credential-free external liveness check for a configured deployment."""
import json
import os
import time
from collections.abc import Callable
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

MAX_BODY_BYTES = 512
ATTEMPTS = 3


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        # Never follow an unreviewed destination.
        return None


def valid_health_url(url: str) -> bool:
    if not url or any(char.isspace() or ord(char) < 32 for char in url):
        return False
    try:
        parts = urlsplit(url)
        return (
            parts.scheme == "https" and bool(parts.hostname)
            and parts.port in (None, 443)
            and parts.username is None and parts.password is None
            and parts.path == "/health" and not parts.query and not parts.fragment
        )
    except ValueError:
        return False


def check_health(url: str, *, sleep: Callable[[float], None] = time.sleep) -> bool:
    if not valid_health_url(url):
        return False
    opener = build_opener(NoRedirect())
    for attempt in range(ATTEMPTS):
        try:
            with opener.open(url, timeout=10) as response:
                data = response.read(MAX_BODY_BYTES + 1)
                if (
                    response.status == 200
                    and len(data) <= MAX_BODY_BYTES
                    and json.loads(data) == {"status": "ok"}
                ):
                    return True
        except (URLError, HTTPError, HTTPException, OSError, ValueError):
            # Do not include the configured URL or response body in CI logs.
            pass
        if attempt < ATTEMPTS - 1:
            sleep(3)
    return False


def main() -> int:
    url = os.environ.get("FOURTHDAHN_HEALTH_URL", "")
    if not valid_health_url(url):
        print("Health probe requires an HTTPS /health URL with no credentials or query.")
        return 1
    if check_health(url):
        print("FourthDahn liveness check passed.")
        return 0
    print("FourthDahn liveness check failed after bounded retries.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
