"""Polite HTTP for job boards: conditional GETs, gzip, one host at a time.

The etiquette is fixed by D20: at least one second between requests to a host,
``If-None-Match`` with the stored ETag so an unchanged board costs one 304, and
``Retry-After`` honoured when a board asks us to wait.
"""

import time
import urllib.error
import urllib.request
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from http.client import HTTPResponse
from typing import Protocol
from urllib.parse import urlsplit

USER_AGENT = "shortlist-poller/0.1 (+https://github.com/corsilabs/shortlist)"
# Large boards run to about 15 MB (Ashby, uncompressed); refuse anything far past that.
MAX_BYTES = 32 * 1024 * 1024


class FetchError(Exception):
    """The request did not get an HTTP answer: timeout, refused, too large."""


@dataclass(frozen=True, slots=True)
class FetchResult:
    status: int
    etag: str | None
    body: bytes
    retry_after: float | None = None


class Fetcher(Protocol):
    def __call__(self, url: str, etag: str | None) -> FetchResult: ...


class HostThrottle:
    """Keeps requests to the same host at least ``min_interval`` seconds apart."""

    def __init__(
        self,
        min_interval: float = 1.0,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._min_interval = min_interval
        self._clock = clock
        self._sleep = sleep
        self._last: dict[str, float] = {}

    def wait(self, host: str) -> None:
        last = self._last.get(host)
        if last is not None:
            remaining = self._min_interval - (self._clock() - last)
            if remaining > 0:
                self._sleep(remaining)
        self._last[host] = self._clock()


def parse_retry_after(value: str | None, now: datetime) -> float | None:
    """Seconds to wait from a ``Retry-After`` header: a number or an HTTP date."""
    if value is None:
        return None
    value = value.strip()
    if value.isdigit():
        return float(value)
    try:
        when = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    return max(0.0, (when - now).total_seconds())


class UrllibFetcher:
    """Fetches with the standard library; one request at a time per instance."""

    def __init__(
        self,
        throttle: HostThrottle,
        *,
        timeout: float = 30,
        max_bytes: int = MAX_BYTES,
        allow_http: bool = False,
    ) -> None:
        self._throttle = throttle
        self._timeout = timeout
        self._max_bytes = max_bytes
        self._allow_http = allow_http

    def __call__(self, url: str, etag: str | None) -> FetchResult:
        parts = urlsplit(url)
        if parts.scheme != "https" and not self._allow_http:
            raise FetchError(f"refusing a non-https URL: {url}")
        headers = {"Accept-Encoding": "gzip", "User-Agent": USER_AGENT}
        if etag:
            headers["If-None-Match"] = etag
        request = urllib.request.Request(url, headers=headers)
        self._throttle.wait(parts.netloc)
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                return self._result(response, response.status)
        except urllib.error.HTTPError as error:
            # 304, 404, 429 and 5xx arrive here; they are answers, not failures.
            with error:
                return self._result(error, error.code)
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise FetchError(f"{parts.netloc}: {error}") from error

    def _result(self, response: HTTPResponse | urllib.error.HTTPError, status: int) -> FetchResult:
        body = response.read(self._max_bytes + 1)
        if response.headers.get("Content-Encoding") == "gzip":
            # Bounded, so a small compressed body cannot expand without limit.
            inflater = zlib.decompressobj(16 + zlib.MAX_WBITS)
            try:
                body = inflater.decompress(body, self._max_bytes + 1)
            except zlib.error as error:
                raise FetchError(f"bad gzip body: {error}") from error
        if len(body) > self._max_bytes:
            raise FetchError(f"body larger than {self._max_bytes} bytes")
        return FetchResult(
            status=status,
            etag=response.headers.get("ETag"),
            body=body if status == 200 else b"",
            retry_after=parse_retry_after(response.headers.get("Retry-After"), datetime.now(UTC)),
        )
