"""The HTTP fetcher and per-host politeness, against a local server."""

import gzip
import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from shortlist.discovery.http import (
    FetchError,
    HostThrottle,
    UrllibFetcher,
    parse_retry_after,
)

BODY = b'{"jobs": []}'
ETAG = 'W/"abc"'


class Handler(BaseHTTPRequestHandler):
    seen: list[dict[str, str]] = []  # noqa: RUF012 - shared with the test

    def do_GET(self) -> None:
        Handler.seen.append(dict(self.headers.items()))
        if self.path == "/jobs":
            if self.headers.get("If-None-Match") == ETAG:
                self.send_response(304)
                self.send_header("ETag", ETAG)
                self.end_headers()
                return
            payload = gzip.compress(BODY)
            self.send_response(200)
            self.send_header("ETag", ETAG)
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        elif self.path == "/busy":
            self.send_response(429)
            self.send_header("Retry-After", "120")
            self.end_headers()
        elif self.path == "/bomb":
            payload = gzip.compress(b"x" * 50_000)
            self.send_response(200)
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        elif self.path == "/big":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"x" * 5000)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def server() -> Iterator[str]:
    Handler.seen = []
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def fetcher(**kwargs: object) -> UrllibFetcher:
    return UrllibFetcher(HostThrottle(min_interval=0), allow_http=True, **kwargs)  # type: ignore[arg-type]


def test_200_is_decompressed_and_carries_the_etag(server: str) -> None:
    result = fetcher()(f"{server}/jobs", None)
    assert (result.status, result.etag, result.body) == (200, ETAG, BODY)
    sent = Handler.seen[0]
    assert sent["Accept-Encoding"] == "gzip"
    assert "If-None-Match" not in sent
    assert sent["User-Agent"].startswith("shortlist-poller/")


def test_the_etag_turns_a_repeat_into_a_304(server: str) -> None:
    result = fetcher()(f"{server}/jobs", ETAG)
    assert (result.status, result.body) == (304, b"")
    assert Handler.seen[0]["If-None-Match"] == ETAG


def test_429_returns_retry_after(server: str) -> None:
    result = fetcher()(f"{server}/busy", None)
    assert (result.status, result.retry_after) == (429, 120)


def test_404_is_a_result_not_an_error(server: str) -> None:
    assert fetcher()(f"{server}/gone", None).status == 404


def test_an_oversized_body_is_refused(server: str) -> None:
    with pytest.raises(FetchError, match="larger than"):
        fetcher(max_bytes=1000)(f"{server}/big", None)


def test_a_small_gzip_body_cannot_expand_past_the_limit(server: str) -> None:
    with pytest.raises(FetchError, match="larger than"):
        fetcher(max_bytes=1000)(f"{server}/bomb", None)


def test_a_refused_connection_is_a_fetch_error() -> None:
    with pytest.raises(FetchError):
        fetcher(timeout=2)("http://127.0.0.1:9/jobs", None)


def test_plain_http_is_refused_by_default() -> None:
    with pytest.raises(FetchError, match="https"):
        UrllibFetcher(HostThrottle())("http://example.invalid/jobs", None)


def test_the_throttle_spaces_requests_to_one_host() -> None:
    clock = [100.0]
    slept: list[float] = []

    def sleep(seconds: float) -> None:
        slept.append(seconds)
        clock[0] += seconds

    throttle = HostThrottle(min_interval=1.0, clock=lambda: clock[0], sleep=sleep)
    throttle.wait("api.lever.co")
    clock[0] += 0.25
    throttle.wait("api.lever.co")
    throttle.wait("api.ashbyhq.com")
    assert slept == [0.75]


def test_retry_after_accepts_seconds_or_a_date() -> None:
    now = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
    assert parse_retry_after("30", now) == 30
    later = format_datetime(now + timedelta(minutes=2), usegmt=True)
    assert parse_retry_after(later, now) == 120
    assert parse_retry_after("soon", now) is None
    assert parse_retry_after(None, now) is None
