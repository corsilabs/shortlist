"""One poll of one board: what is new, edited or closed, and when to poll next.

The rules come from the architecture (states 2 and 3):

- A repeat poll sends the stored ETag; a 304 means the list is unchanged.
- New = an ID not seen before, or one that closed and came back.
- Edited = the posting's content hash changed (it covers Greenhouse's
  ``updated_at``, and the description on Lever and Ashby).
- A posting missing from two good fetches in a row is closed. A 304 is a good
  fetch: it confirms the last list, so a posting already missing from it counts
  a second miss, and every other posting is still listed.
- 429, 5xx, a network error or a body that does not parse is not a good fetch.
  Nothing closes; the board backs off 1, 5, then 30 minutes, or longer if
  ``Retry-After`` asks.
- Any other status (a 404 when a company leaves the ATS) is a board error for
  the owner to look at; nothing closes.
"""

import random
from datetime import datetime, timedelta
from typing import Literal, Self

from pydantic import Field, model_validator

from shortlist._base import FrozenModel
from shortlist.discovery.boards import Board, BoardParseError, Posting, board_url, parse_board
from shortlist.discovery.http import Fetcher, FetchError, FetchResult

CLOSE_AFTER_MISSES = 2
BACKOFF = (timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=30))
POLL_INTERVAL = timedelta(hours=6)
POLL_JITTER = timedelta(minutes=30)


Status = Literal["open", "closed"]


class TrackedPosting(FrozenModel):
    """One posting's memory between polls.

    The counters and the status must agree: a posting is closed exactly when
    it has missed ``CLOSE_AFTER_MISSES`` good fetches. The model refuses any
    other combination, so no caller can store an impossible state.
    """

    content_hash: str
    missed_fetches: int = Field(default=0, ge=0)
    status: Status = "open"

    @model_validator(mode="after")
    def _status_matches_misses(self) -> Self:
        closed = self.missed_fetches >= CLOSE_AFTER_MISSES
        if closed != (self.status == "closed"):
            raise ValueError(
                f"status {self.status!r} does not match {self.missed_fetches} missed fetches"
            )
        return self


class BoardState(FrozenModel):
    """What the poller remembers about a board between polls."""

    etag: str | None = None
    postings: dict[str, TrackedPosting] = Field(default_factory=dict)
    failures: int = 0
    next_poll_after: datetime | None = None
    last_status: int | None = None


class PollResult(FrozenModel):
    outcome: Literal["fetched", "not_modified", "retry", "board_error"]
    state: BoardState
    new: list[Posting] = Field(default_factory=list)
    edited: list[Posting] = Field(default_factory=list)
    closed: list[str] = Field(default_factory=list)


def poll_board(board: Board, state: BoardState, fetch: Fetcher, now: datetime) -> PollResult:
    try:
        response = fetch(board_url(board), state.etag)
    except FetchError:
        return _retry(state, now, status=None, retry_after=None)

    if response.status == 304:
        # Same list as the last good fetch: what was on it still is, and what
        # was already missing is missing again.
        still_listed = {i for i, p in state.postings.items() if p.missed_fetches == 0}
        missed, closed = _count_misses(state.postings, seen=still_listed)
        new_state = state.model_copy(
            update={"postings": missed, "failures": 0, "next_poll_after": None, "last_status": 304}
        )
        return PollResult(outcome="not_modified", state=new_state, closed=closed)

    if response.status == 429 or response.status >= 500:
        return _retry(state, now, status=response.status, retry_after=response.retry_after)

    if response.status != 200:
        return PollResult(
            outcome="board_error", state=state.model_copy(update={"last_status": response.status})
        )

    try:
        postings = parse_board(board, response.body)
    except BoardParseError:
        return _retry(state, now, status=200, retry_after=None)
    return _apply(state, postings, response)


def next_poll_at(now: datetime, rng: random.Random) -> datetime:
    """Six hours from now, give or take up to 30 minutes, so boards do not align."""
    jitter = rng.uniform(-1, 1) * POLL_JITTER.total_seconds()
    return now + POLL_INTERVAL + timedelta(seconds=jitter)


def _apply(state: BoardState, postings: list[Posting], response: FetchResult) -> PollResult:
    tracked = dict(state.postings)
    new: list[Posting] = []
    edited: list[Posting] = []
    for posting in postings:
        digest = posting.content_hash
        before = tracked.get(posting.external_id)
        if before is None or before.status == "closed":
            new.append(posting)
        elif before.content_hash != digest:
            edited.append(posting)
        tracked[posting.external_id] = TrackedPosting(content_hash=digest)
    missed, closed = _count_misses(tracked, seen={p.external_id for p in postings})
    new_state = BoardState(etag=response.etag, postings=missed, last_status=200)
    return PollResult(outcome="fetched", state=new_state, new=new, edited=edited, closed=closed)


def _count_misses(
    tracked: dict[str, TrackedPosting], seen: set[str]
) -> tuple[dict[str, TrackedPosting], list[str]]:
    updated: dict[str, TrackedPosting] = {}
    closed: list[str] = []
    for external_id, posting in tracked.items():
        if external_id in seen or posting.status == "closed":
            updated[external_id] = posting
            continue
        misses = posting.missed_fetches + 1
        status: Status = "open"
        if misses >= CLOSE_AFTER_MISSES:
            status = "closed"
            closed.append(external_id)
        # Built fresh, not with model_copy, which would skip the model's checks.
        updated[external_id] = TrackedPosting(
            content_hash=posting.content_hash, missed_fetches=misses, status=status
        )
    return updated, closed


def _retry(
    state: BoardState, now: datetime, *, status: int | None, retry_after: float | None
) -> PollResult:
    wait = BACKOFF[min(state.failures, len(BACKOFF) - 1)]
    if retry_after is not None:
        wait = max(wait, timedelta(seconds=retry_after))
    new_state = state.model_copy(
        update={
            "failures": state.failures + 1,
            "next_poll_after": now + wait,
            "last_status": status,
        }
    )
    return PollResult(outcome="retry", state=new_state)
