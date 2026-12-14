"""The scheduled run: poll every due board, store what changed, hand on what needs scoring.

For each due board, in order of the oldest poll first:

1. Load its postings and build the poller's memory from them. A posting's
   remembered hash is the one last *dispatched*, so content that never reached
   the screen shows as edited and is handed on again.
2. Poll it with ``poll_board``, which owns the ETag, change detection, missed
   fetches, closing and back-off. A board with a pending posting is fetched
   without its ETag, because a 304 carries no text to score.
3. Save the poll in one transaction.
4. Dispatch each new or edited posting (D37). A posting the scorer would refuse
   for length is recorded and not dispatched, so it is not retried every run.

A board that fails, at any step, is recorded and the run moves on. So is a
posting that fails to dispatch; it stays pending and is tried on the next run.
The run stops starting work when ``time_left`` falls under ``reserve``; what is
left is picked up next time.

Nothing here reads a clock or a network directly: ``now``, ``fetch``, the store
and the dispatcher are all passed in.
"""

import json
from collections import Counter
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from typing import Literal

from pydantic import Field

from shortlist._base import FrozenModel
from shortlist.discovery.http import Fetcher, FetchResult
from shortlist.discovery.models import Posting
from shortlist.discovery.poll import (
    CLOSE_AFTER_MISSES,
    BoardState,
    PollResult,
    TrackedPosting,
    poll_board,
)
from shortlist.intake.dispatch import Dispatched, Dispatcher, ScoringJob, safe_error
from shortlist.intake.store import (
    AssessmentRecord,
    BoardRow,
    ListedPosting,
    PollRecord,
    PostingRow,
    PostingStore,
    posting_id,
)
from shortlist.scoring import MAX_POSTING_CHARACTERS

SCHEDULE_SLACK = timedelta(hours=1)
"""A board is due this early, so a run that fires a little early or late does not skip it."""

RESERVE_SECONDS = 60.0
"""Stop starting work with this much time left, so the run can finish and log."""

BoardOutcome = Literal["fetched", "not_modified", "retry", "board_error", "failed", "deferred"]
PostingOutcome = Dispatched | Literal["too_long", "failed", "deferred"]


class BoardReport(FrozenModel):
    board: str
    outcome: BoardOutcome
    http_status: int | None = None
    new: int = 0
    edited: int = 0
    retried: int = 0
    """Unchanged content that had not reached the screen before."""
    closed: int = 0
    postings: dict[str, int] = Field(default_factory=dict)
    """How many postings ended in each outcome: scored, unsafe, queued, failed and so on."""
    errors: tuple[str, ...] = ()


class RunSummary(FrozenModel):
    started_at: datetime
    boards_enabled: int
    boards_due: int
    requests: int
    model_calls: int
    screen_calls: int
    boards: tuple[BoardReport, ...]

    def totals(self) -> dict[str, int]:
        counts: Counter[str] = Counter()
        for report in self.boards:
            counts[f"boards_{report.outcome}"] += 1
            counts.update(new=report.new, edited=report.edited, retried=report.retried)
            counts.update(closed=report.closed)
            counts.update(report.postings)
        return dict(sorted(counts.items()))

    def errors(self) -> list[dict[str, str]]:
        return [{"board": r.board, "error": e} for r in self.boards for e in r.errors]

    def log_line(self) -> str:
        """One JSON line for CloudWatch Logs Insights. Holds no posting text."""
        return json.dumps(
            {
                "event": "daily_run",
                "started_at": self.started_at.isoformat(),
                "boards_enabled": self.boards_enabled,
                "boards_due": self.boards_due,
                "requests": self.requests,
                "model_calls": self.model_calls,
                "screen_calls": self.screen_calls,
                **self.totals(),
                "errors": self.errors(),
            },
            sort_keys=True,
            separators=(",", ":"),
        )


def is_due(board: BoardRow, now: datetime) -> bool:
    if not board.enabled:
        return False
    if board.next_poll_after is not None and now < board.next_poll_after:
        return False
    if board.last_polled_at is None:
        return True
    return now - board.last_polled_at >= board.poll_interval - SCHEDULE_SLACK


def run_daily(
    store: PostingStore,
    fetch: Fetcher,
    dispatcher: Dispatcher,
    now: datetime,
    *,
    time_left: Callable[[], float] | None = None,
    reserve: float = RESERVE_SECONDS,
) -> RunSummary:
    counted = _CountingFetch(fetch)
    boards = store.enabled_boards()
    due = sorted(
        (b for b in boards if is_due(b, now)),
        key=lambda b: (b.last_polled_at is not None, b.last_polled_at or now, b.id),
    )

    def out_of_time() -> bool:
        return time_left is not None and time_left() < reserve

    reports = [_run_board(store, counted, dispatcher, board, now, out_of_time) for board in due]
    return RunSummary(
        started_at=now,
        boards_enabled=len(boards),
        boards_due=len(due),
        requests=counted.requests,
        model_calls=dispatcher.usage.model_calls,
        screen_calls=dispatcher.usage.screen_calls,
        boards=tuple(reports),
    )


class _CountingFetch:
    def __init__(self, fetch: Fetcher) -> None:
        self._fetch = fetch
        self.requests = 0

    def __call__(self, url: str, etag: str | None) -> FetchResult:
        self.requests += 1
        return self._fetch(url, etag)


def _run_board(
    store: PostingStore,
    fetch: Fetcher,
    dispatcher: Dispatcher,
    board: BoardRow,
    now: datetime,
    out_of_time: Callable[[], bool],
) -> BoardReport:
    if out_of_time():
        return BoardReport(board=board.name, outcome="deferred")
    try:
        rows = {row.external_id: row for row in store.board_postings(board.id)}
        result = poll_board(board.board, _state(board, list(rows.values())), fetch, now)
        store.save_poll(_record(board, rows, result, now))
    # One board's failure (a store error, a bug in one adapter) must not stop the others.
    except Exception as error:
        return BoardReport(board=board.name, outcome="failed", errors=(safe_error(error),))

    changed = [*result.new, *result.edited]
    outcomes: Counter[str] = Counter()
    errors: list[str] = []
    for posting in changed:
        outcome, problem = _dispatch(store, dispatcher, board, posting, out_of_time)
        outcomes[outcome] += 1
        if problem:
            errors.append(f"{posting.external_id}: {problem}")
    if result.outcome in ("retry", "board_error"):
        status = result.state.last_status
        errors.append(f"{result.outcome} ({f'HTTP {status}' if status else 'no answer'})")
    kinds = Counter(_kind(rows.get(p.external_id), p) for p in changed)
    return BoardReport(
        board=board.name,
        outcome=result.outcome,
        http_status=result.state.last_status,
        new=kinds["new"],
        edited=kinds["edited"],
        retried=kinds["retried"],
        closed=len(result.closed),
        postings=dict(sorted(outcomes.items())),
        errors=tuple(errors),
    )


def _state(board: BoardRow, rows: Sequence[PostingRow]) -> BoardState:
    tracked = {
        row.external_id: TrackedPosting(
            content_hash=row.dispatched_hash or "",
            missed_fetches=min(row.missed_fetches, CLOSE_AFTER_MISSES),
            status="closed" if row.missed_fetches >= CLOSE_AFTER_MISSES else "open",
        )
        for row in rows
    }
    pending = any(row.pending for row in rows)
    return BoardState(
        etag=None if pending else board.etag,
        postings=tracked,
        failures=board.failures,
        next_poll_after=board.next_poll_after,
        last_status=board.last_status,
    )


def _record(
    board: BoardRow, rows: dict[str, PostingRow], result: PollResult, now: datetime
) -> PollRecord:
    state = result.state
    changed = {p.external_id: ListedPosting.of(p, board.company) for p in result.edited}
    changed |= {p.external_id: ListedPosting.of(p, board.company) for p in result.new}
    seen: list[str] = []
    missed: dict[str, int] = {}
    if result.outcome in ("fetched", "not_modified"):
        for external_id, tracked in state.postings.items():
            if external_id in changed:
                continue
            before = rows.get(external_id)
            if tracked.missed_fetches == 0:
                seen.append(external_id)
            elif before is None or before.missed_fetches != tracked.missed_fetches:
                missed[external_id] = tracked.missed_fetches
    return PollRecord(
        board_id=board.id,
        polled_at=now,
        # Only a full fetch replaces the ETag. A board polled without it, because a posting
        # was pending, keeps the stored one if that poll failed.
        etag=state.etag if result.outcome == "fetched" else board.etag,
        last_status=state.last_status,
        failures=state.failures,
        next_poll_after=state.next_poll_after,
        changed=tuple(changed.values()),
        seen=tuple(seen),
        missed=missed,
    )


def _dispatch(
    store: PostingStore,
    dispatcher: Dispatcher,
    board: BoardRow,
    posting: Posting,
    out_of_time: Callable[[], bool],
) -> tuple[PostingOutcome, str | None]:
    key = posting_id(board.id, posting.external_id)
    if posting.description and len(posting.description) > MAX_POSTING_CHARACTERS:
        # The scorer refuses it whole (D35); recorded so it is not fetched and refused every run.
        store.save_assessment(
            AssessmentRecord(posting_id=key, content_hash=posting.content_hash, status="open")
        )
        return "too_long", None
    if out_of_time():
        return "deferred", None
    job = ScoringJob(posting_id=key, board_id=board.id, company=board.company, posting=posting)
    try:
        return dispatcher.dispatch(job), None
    except Exception as error:
        return "failed", safe_error(error)


def _kind(before: PostingRow | None, posting: Posting) -> str:
    if before is None or before.status == "closed":
        return "new"
    if before.content_hash != posting.content_hash:
        return "edited"
    return "retried"
