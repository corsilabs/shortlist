"""Change detection, closing and back-off for one board poll."""

import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pydantic import ValidationError

from shortlist.discovery.boards import Board
from shortlist.discovery.http import FetchError, FetchResult
from shortlist.discovery.poll import (
    BoardState,
    Status,
    TrackedPosting,
    next_poll_at,
    poll_board,
)

FIXTURES = Path(__file__).parent / "fixtures" / "boards"
LEVER = Board(ats="lever", token="contosoanalytics", company="Contoso Analytics")
NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
FIRST_ID = "0b6f3a52-1c1d-4f6e-9a51-3d9e6f0a1001"
SECOND_ID = "0b6f3a52-1c1d-4f6e-9a51-3d9e6f0a1002"


def lever_body(*, drop: str | None = None, edit: str | None = None) -> bytes:
    raw = json.loads((FIXTURES / "lever.json").read_bytes())
    raw = [job for job in raw if job["id"] != drop]
    for job in raw:
        if job["id"] == edit:
            job["descriptionPlain"] += " Travel 20%."
    return json.dumps(raw).encode()


class FakeFetch:
    """Returns queued responses and records each request."""

    def __init__(self, *responses: FetchResult | Exception) -> None:
        self.responses = list(responses)
        self.requests: list[tuple[str, str | None]] = []

    def __call__(self, url: str, etag: str | None) -> FetchResult:
        self.requests.append((url, etag))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def ok(body: bytes, etag: str = 'W/"v1"') -> FetchResult:
    return FetchResult(status=200, etag=etag, body=body)


def not_modified() -> FetchResult:
    return FetchResult(status=304, etag='W/"v1"', body=b"")


def first_poll() -> BoardState:
    return poll_board(LEVER, BoardState(), FakeFetch(ok(lever_body())), NOW).state


def test_first_poll_reports_every_posting_as_new() -> None:
    fetch = FakeFetch(ok(lever_body()))
    result = poll_board(LEVER, BoardState(), fetch, NOW)
    assert result.outcome == "fetched"
    assert {p.external_id for p in result.new} == {FIRST_ID, SECOND_ID}
    assert result.edited == []
    assert result.closed == []
    assert result.state.etag == 'W/"v1"'
    assert fetch.requests == [("https://api.lever.co/v0/postings/contosoanalytics?mode=json", None)]


def test_repeat_poll_sends_the_etag_and_a_304_changes_nothing() -> None:
    state = first_poll()
    fetch = FakeFetch(not_modified())
    result = poll_board(LEVER, state, fetch, NOW)
    assert fetch.requests[0][1] == 'W/"v1"'
    assert result.outcome == "not_modified"
    assert (result.new, result.edited, result.closed) == ([], [], [])
    assert result.state.model_dump() == {**state.model_dump(), "last_status": 304}


def test_an_unchanged_body_reports_nothing() -> None:
    result = poll_board(LEVER, first_poll(), FakeFetch(ok(lever_body(), 'W/"v2"')), NOW)
    assert (result.new, result.edited, result.closed) == ([], [], [])
    assert result.state.etag == 'W/"v2"'


def test_an_edited_posting_is_reported_once() -> None:
    result = poll_board(LEVER, first_poll(), FakeFetch(ok(lever_body(edit=FIRST_ID))), NOW)
    assert [p.external_id for p in result.edited] == [FIRST_ID]
    again = poll_board(LEVER, result.state, FakeFetch(ok(lever_body(edit=FIRST_ID))), NOW)
    assert again.edited == []


def test_a_removed_posting_closes_after_two_missed_fetches() -> None:
    once = poll_board(LEVER, first_poll(), FakeFetch(ok(lever_body(drop=SECOND_ID))), NOW)
    assert once.closed == []
    assert once.state.postings[SECOND_ID].missed_fetches == 1
    twice = poll_board(LEVER, once.state, FakeFetch(ok(lever_body(drop=SECOND_ID))), NOW)
    assert twice.closed == [SECOND_ID]
    assert twice.state.postings[SECOND_ID].status == "closed"
    thrice = poll_board(LEVER, twice.state, FakeFetch(ok(lever_body(drop=SECOND_ID))), NOW)
    assert thrice.closed == []


def test_a_304_counts_as_a_second_miss() -> None:
    once = poll_board(LEVER, first_poll(), FakeFetch(ok(lever_body(drop=SECOND_ID))), NOW)
    result = poll_board(LEVER, once.state, FakeFetch(not_modified()), NOW)
    assert result.closed == [SECOND_ID]


def test_a_posting_that_returns_before_closing_is_kept() -> None:
    once = poll_board(LEVER, first_poll(), FakeFetch(ok(lever_body(drop=SECOND_ID))), NOW)
    back = poll_board(LEVER, once.state, FakeFetch(ok(lever_body())), NOW)
    assert back.new == []
    assert back.state.postings[SECOND_ID].missed_fetches == 0


def test_a_closed_posting_that_returns_is_new_again() -> None:
    state = first_poll()
    for _ in range(2):
        state = poll_board(LEVER, state, FakeFetch(ok(lever_body(drop=SECOND_ID))), NOW).state
    result = poll_board(LEVER, state, FakeFetch(ok(lever_body())), NOW)
    assert [p.external_id for p in result.new] == [SECOND_ID]
    assert result.state.postings[SECOND_ID].status == "open"


def test_a_garbled_200_is_not_a_good_fetch() -> None:
    state = first_poll()
    result = poll_board(LEVER, state, FakeFetch(ok(b"<html>maintenance</html>")), NOW)
    assert result.outcome == "retry"
    assert result.state.postings == state.postings
    assert result.state.failures == 1


@pytest.mark.parametrize(("failures", "minutes"), [(0, 1), (1, 5), (2, 30), (7, 30)])
def test_server_errors_back_off_1_5_30_minutes(failures: int, minutes: int) -> None:
    state = first_poll().model_copy(update={"failures": failures})
    fetch = FakeFetch(FetchResult(status=503, etag=None, body=b""))
    result = poll_board(LEVER, state, fetch, NOW)
    assert result.outcome == "retry"
    assert result.state.failures == failures + 1
    assert result.state.next_poll_after == NOW + timedelta(minutes=minutes)
    assert result.state.postings == state.postings


def test_retry_after_wins_when_it_is_longer() -> None:
    fetch = FakeFetch(FetchResult(status=429, etag=None, body=b"", retry_after=600))
    result = poll_board(LEVER, first_poll(), fetch, NOW)
    assert result.state.next_poll_after == NOW + timedelta(minutes=10)
    assert result.state.last_status == 429


def test_a_network_error_backs_off() -> None:
    result = poll_board(LEVER, first_poll(), FakeFetch(FetchError("timed out")), NOW)
    assert result.outcome == "retry"
    assert result.state.next_poll_after == NOW + timedelta(minutes=1)
    assert result.state.last_status is None


def test_a_good_fetch_clears_the_back_off() -> None:
    state = first_poll().model_copy(update={"failures": 2, "next_poll_after": NOW})
    result = poll_board(LEVER, state, FakeFetch(ok(lever_body())), NOW)
    assert result.state.failures == 0
    assert result.state.next_poll_after is None


def test_a_missing_board_is_reported_and_closes_nothing() -> None:
    state = first_poll()
    result = poll_board(LEVER, state, FakeFetch(FetchResult(status=404, etag=None, body=b"")), NOW)
    assert result.outcome == "board_error"
    assert result.closed == []
    assert result.state.postings == state.postings
    assert result.state.last_status == 404


def test_next_poll_is_six_hours_give_or_take_thirty_minutes() -> None:
    rng = random.Random(7)
    times = [next_poll_at(NOW, rng) for _ in range(200)]
    assert all(NOW + timedelta(hours=5.5) <= t <= NOW + timedelta(hours=6.5) for t in times)
    assert len(set(times)) > 100


def test_repeated_304s_never_close_listed_postings() -> None:
    state = first_poll()
    for _ in range(3):
        result = poll_board(LEVER, state, FakeFetch(not_modified()), NOW)
        assert result.closed == []
        state = result.state
    assert all(p.missed_fetches == 0 for p in state.postings.values())


@pytest.mark.parametrize(
    ("status", "missed"),
    [("closed", 0), ("closed", 1), ("open", 2), ("open", -1)],
)
def test_tracked_posting_rejects_impossible_counters(status: Status, missed: int) -> None:
    with pytest.raises(ValidationError):
        TrackedPosting(content_hash="a" * 64, missed_fetches=missed, status=status)


@pytest.mark.parametrize(("status", "missed"), [("open", 0), ("open", 1), ("closed", 2)])
def test_tracked_posting_accepts_real_counters(status: Status, missed: int) -> None:
    TrackedPosting(content_hash="a" * 64, missed_fetches=missed, status=status)
