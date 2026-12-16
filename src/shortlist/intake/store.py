"""Where the scheduled run keeps boards and postings: the interface, and an in-memory store.

Field names are the columns of ``company_boards`` and ``postings`` in
``docs/data-model.md``, so the Data API adapter maps one to one. D37 adds three
columns: ``company_boards.failures`` and ``next_poll_after`` carry the poller's
back-off and ``Retry-After`` from one run to the next, and
``postings.dispatched_hash`` records which content was handed to screening and
scoring.

A posting is *pending* while it is listed and its ``content_hash`` differs from
its ``dispatched_hash``: it was stored, but never reached the screen. The run
fetches a board with pending postings in full, without its ETag, so a run that
dies between storing a posting and handing it on loses nothing.

Each write method states exactly what it changes. The adapter must do the same
in SQL, and ``save_poll`` must be one transaction: an ETag saved without the
postings it describes would let the next 304 hide them for good.
"""

import uuid
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from typing import Any, Literal, Protocol

from pydantic import Field

from shortlist._base import FrozenModel
from shortlist.discovery.models import Ats, Board, BoardToken, Posting
from shortlist.discovery.poll import CLOSE_AFTER_MISSES

PostingStatus = Literal["open", "closed", "unsafe"]

_POSTING_IDS = uuid.uuid5(uuid.NAMESPACE_URL, "https://github.com/corsilabs/shortlist/postings")


def posting_id(board_id: str, external_id: str) -> str:
    """The same ID every time for the same posting, so a repeated insert cannot duplicate it."""
    return str(uuid.uuid5(_POSTING_IDS, f"{board_id}/{external_id}"))


class BoardRow(FrozenModel):
    """One row of ``company_boards``."""

    id: str
    company: str
    ats: Ats
    board_token: BoardToken
    etag: str | None = None
    last_polled_at: datetime | None = None
    last_status: int | None = None
    poll_interval: timedelta = timedelta(hours=6)
    enabled: bool = True
    failures: int = Field(default=0, ge=0)
    """Polls in a row that were not good fetches (D37 column). Picks the back-off step."""
    next_poll_after: datetime | None = None
    """Set by a back-off or ``Retry-After`` (D37 column); the board is not polled before it."""

    @property
    def board(self) -> Board:
        return Board(ats=self.ats, token=self.board_token, company=self.company)

    @property
    def name(self) -> str:
        return f"{self.ats}/{self.board_token}"


class PostingRow(FrozenModel):
    """The columns of ``postings`` that this job reads or writes.

    It never writes ``closes_at``, ``questions``, ``passed_at``, ``pass_reason``
    or ``embedding``; those belong to other steps and the owner.
    """

    id: str
    board_id: str
    external_id: str
    company: str
    title: str
    location: str | None
    apply_url: str
    content_hash: str
    first_seen_at: datetime
    last_seen_at: datetime
    missed_fetches: int = Field(default=0, ge=0)
    status: PostingStatus = "open"
    requirements: dict[str, Any] | None = None
    fit_score: int | None = None
    fit_rationale: str | None = None
    dispatched_hash: str | None = None
    """The content hash last handed to screening and scoring (D37 column)."""

    @property
    def pending(self) -> bool:
        listed = self.status != "closed" and self.missed_fetches == 0
        return listed and self.dispatched_hash != self.content_hash


class ListedPosting(FrozenModel):
    """What a board's list says about one new or edited posting: the listing columns."""

    external_id: str
    company: str
    title: str
    location: str | None
    apply_url: str
    content_hash: str

    @classmethod
    def of(cls, posting: Posting, company: str) -> "ListedPosting":
        return cls(
            external_id=posting.external_id,
            company=company,
            title=posting.title,
            location=posting.location,
            apply_url=posting.apply_url,
            content_hash=posting.content_hash,
        )


class PollRecord(FrozenModel):
    """Everything one poll of one board changes. Saved in one transaction."""

    board_id: str
    polled_at: datetime
    etag: str | None
    last_status: int | None
    failures: int = Field(ge=0)
    next_poll_after: datetime | None
    changed: tuple[ListedPosting, ...] = ()
    """New or edited postings: insert, or update the listing columns and ``content_hash``."""
    seen: tuple[str, ...] = ()
    """External IDs of other postings still listed: ``last_seen_at`` now, no misses."""
    missed: Mapping[str, int] = Field(default_factory=dict)
    """External ID to its new ``missed_fetches``. Reaching two closes an open posting."""


class AssessmentRecord(FrozenModel):
    """The result of screening and scoring one posting's content."""

    posting_id: str
    content_hash: str
    """The content that was assessed. A row that has moved on since is not overwritten."""
    status: Literal["open", "unsafe"]
    requirements: dict[str, Any] | None = None
    fit_score: int | None = None
    fit_rationale: str | None = None


class PostingStore(Protocol):
    def enabled_boards(self) -> Sequence[BoardRow]:
        """Every board with ``enabled`` true. Whether each is due is decided in code."""
        ...

    def board_postings(self, board_id: str) -> Sequence[PostingRow]:
        """Every posting of the board, closed ones included."""
        ...

    def get_posting(self, posting_id: str) -> PostingRow | None: ...

    def save_poll(self, record: PollRecord) -> None:
        """Apply one poll in one transaction.

        - The board: ``etag``, ``last_polled_at`` (the poll time), ``last_status``,
          ``failures`` and ``next_poll_after``.
        - Each ``changed`` posting: insert it with ``id = posting_id(board, external)``,
          ``first_seen_at`` and ``last_seen_at`` the poll time and status ``open``;
          or update its listing columns, ``content_hash`` and ``last_seen_at``, set
          ``missed_fetches`` to 0, and reopen it if it was ``closed``.
        - Each ``seen`` posting: ``last_seen_at`` the poll time, ``missed_fetches`` 0,
          reopened if it was ``closed``.
        - Each ``missed`` posting: ``missed_fetches`` as given; at two or more an
          ``open`` posting becomes ``closed``. An ``unsafe`` one stays ``unsafe``.

        Assessment columns and ``dispatched_hash`` are never touched here.
        """
        ...

    def save_assessment(self, record: AssessmentRecord) -> bool:
        """Write a result, only if the posting's ``content_hash`` is still the one assessed.

        Sets ``requirements``, ``fit_score``, ``fit_rationale`` and ``dispatched_hash``.
        Status becomes the record's, except that a ``closed`` posting stays closed.
        Returns False, and writes nothing, for a missing or stale posting.
        """
        ...

    def mark_dispatched(self, posting_id: str, content_hash: str) -> bool:
        """Set ``dispatched_hash``, only if ``content_hash`` still matches. False otherwise."""
        ...

    def put_back(self, posting_id: str, content_hash: str) -> bool:
        """Clear ``dispatched_hash`` so the next poll queues the posting again (D39).

        Only if ``content_hash`` still matches; False, writing nothing, otherwise.
        """
        ...

    def month_spend(self, month: date) -> int:
        """Micro-dollars spent on screening and scoring in ``month``; 0 if nothing yet."""
        ...

    def add_spend(self, month: date, micros: int, at: datetime) -> int:
        """Add ``micros`` to ``month``'s total in one statement; return the new total."""
        ...


class InMemoryStore:
    """The store as plain dictionaries, with the same rules the SQL adapter must keep."""

    def __init__(self, boards: Sequence[BoardRow] = ()) -> None:
        self.boards: dict[str, BoardRow] = {board.id: board for board in boards}
        self.postings: dict[str, PostingRow] = {}
        self.poll_saves = 0
        self.spend: dict[date, int] = {}

    def enabled_boards(self) -> list[BoardRow]:
        return [board for board in self.boards.values() if board.enabled]

    def board_postings(self, board_id: str) -> list[PostingRow]:
        return [row for row in self.postings.values() if row.board_id == board_id]

    def get_posting(self, posting_id: str) -> PostingRow | None:
        return self.postings.get(posting_id)

    def save_poll(self, record: PollRecord) -> None:
        board = self.boards[record.board_id]
        postings = dict(self.postings)
        for listed in record.changed:
            key = posting_id(record.board_id, listed.external_id)
            before = postings.get(key)
            listing = listed.model_dump()
            if before is None:
                postings[key] = PostingRow(
                    id=key,
                    board_id=record.board_id,
                    first_seen_at=record.polled_at,
                    last_seen_at=record.polled_at,
                    **listing,
                )
            else:
                postings[key] = _updated(
                    before, **listing, last_seen_at=record.polled_at, **_listed(before)
                )
        for external_id in record.seen:
            key = posting_id(record.board_id, external_id)
            before = postings[key]
            postings[key] = _updated(before, last_seen_at=record.polled_at, **_listed(before))
        for external_id, misses in record.missed.items():
            key = posting_id(record.board_id, external_id)
            before = postings[key]
            closes = misses >= CLOSE_AFTER_MISSES and before.status == "open"
            postings[key] = _updated(
                before, missed_fetches=misses, status="closed" if closes else before.status
            )
        # Swapped in whole only after every row was built: all of the poll, or none of it.
        self.boards[record.board_id] = _updated(
            board,
            etag=record.etag,
            last_polled_at=record.polled_at,
            last_status=record.last_status,
            failures=record.failures,
            next_poll_after=record.next_poll_after,
        )
        self.postings = postings
        self.poll_saves += 1

    def save_assessment(self, record: AssessmentRecord) -> bool:
        row = self.postings.get(record.posting_id)
        if row is None or row.content_hash != record.content_hash:
            return False
        self.postings[row.id] = _updated(
            row,
            requirements=record.requirements,
            fit_score=record.fit_score,
            fit_rationale=record.fit_rationale,
            dispatched_hash=record.content_hash,
            status="closed" if row.status == "closed" else record.status,
        )
        return True

    def mark_dispatched(self, posting_id: str, content_hash: str) -> bool:
        row = self.postings.get(posting_id)
        if row is None or row.content_hash != content_hash:
            return False
        self.postings[row.id] = _updated(row, dispatched_hash=content_hash)
        return True

    def put_back(self, posting_id: str, content_hash: str) -> bool:
        row = self.postings.get(posting_id)
        if row is None or row.content_hash != content_hash:
            return False
        self.postings[row.id] = _updated(row, dispatched_hash=None)
        return True

    def month_spend(self, month: date) -> int:
        return self.spend.get(month, 0)

    def add_spend(self, month: date, micros: int, at: datetime) -> int:
        if micros < 0:
            raise ValueError("spend cannot be negative")
        self.spend[month] = self.spend.get(month, 0) + micros
        return self.spend[month]


def _listed(before: PostingRow) -> dict[str, Any]:
    return {"missed_fetches": 0, "status": "open" if before.status == "closed" else before.status}


def _updated[Row: FrozenModel](row: Row, **changes: Any) -> Row:
    # Validated again, unlike model_copy, so a bad value cannot slip into the store.
    return type(row).model_validate({**row.model_dump(), **changes})
