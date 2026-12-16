"""The ``PostingStore`` contract, run against both stores.

Every test here runs twice: on the in-memory store, and on the Data API store
over a fake ``rds-data`` client that executes the store's SQL on SQLite, with the
deployed migration as its schema (``fake_rds_data``). The tests use only the
protocol's methods, so passing both means the SQL keeps the same rules as the
dictionaries. The companies and postings are fictional.
"""

from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, timedelta

import pytest
from pydantic import ValidationError

from fake_rds_data import CLUSTER_ARN, DATABASE, SECRET_ARN, FakeRdsData
from shortlist.intake import (
    AssessmentRecord,
    BoardRow,
    InMemoryStore,
    ListedPosting,
    PollRecord,
    PostingRow,
    PostingStore,
    posting_id,
)
from shortlist.intake.dataapi_store import DataApi, DataApiPostingStore
from shortlist.intake.seed import board_id

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
LATER = NOW + timedelta(hours=6)
BOARD = BoardRow(
    id=board_id("lever", "contoso"), company="Contoso Analytics", ats="lever", board_token="contoso"
)
KEY = posting_id(BOARD.id, "j1")

MakeStore = Callable[[Sequence[BoardRow]], PostingStore]


def insert_board(fake: FakeRdsData, board: BoardRow) -> None:
    def stamp(value: datetime | None) -> str | None:
        return None if value is None else value.isoformat()

    fake.db.execute(
        "insert into company_boards (id, company, ats, board_token, etag, last_polled_at,"
        " last_status, poll_interval, enabled, failures, next_poll_after)"
        " values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            board.id,
            board.company,
            board.ats,
            board.board_token,
            board.etag,
            stamp(board.last_polled_at),
            board.last_status,
            int(board.poll_interval.total_seconds()),
            board.enabled,
            board.failures,
            stamp(board.next_poll_after),
        ),
    )


def data_api_store(boards: Sequence[BoardRow]) -> DataApiPostingStore:
    fake = FakeRdsData()
    for board in boards:
        insert_board(fake, board)
    return DataApiPostingStore(DataApi(fake, CLUSTER_ARN, SECRET_ARN, DATABASE))


@pytest.fixture(params=["in_memory", "data_api"])
def make_store(request: pytest.FixtureRequest) -> MakeStore:
    if request.param == "in_memory":
        return lambda boards: InMemoryStore(boards)
    return data_api_store


@pytest.fixture
def store(make_store: MakeStore) -> PostingStore:
    return make_store([BOARD])


def listed(external_id: str = "j1", content_hash: str = "h1", **changes: str) -> ListedPosting:
    fields = {
        "external_id": external_id,
        "company": "Contoso Analytics",
        "title": "Forward Deployed Engineer",
        "location": "Remote",
        "apply_url": f"https://jobs.lever.co/contoso/{external_id}",
        "content_hash": content_hash,
    }
    return ListedPosting.model_validate({**fields, **changes})


def poll(at: datetime = NOW, **changes: object) -> PollRecord:
    fields: dict[str, object] = {
        "board_id": BOARD.id,
        "polled_at": at,
        "etag": "e1",
        "last_status": 200,
        "failures": 0,
        "next_poll_after": None,
    }
    return PollRecord.model_validate({**fields, **changes})


def stored(store: PostingStore, content_hash: str = "h1") -> PostingStore:
    store.save_poll(poll(changed=(listed(content_hash=content_hash),)))
    return store


def posting(store: PostingStore, key: str = KEY) -> PostingRow:
    row = store.get_posting(key)
    assert row is not None
    return row


def board(store: PostingStore) -> BoardRow:
    (only,) = [b for b in store.enabled_boards() if b.id == BOARD.id]
    return only


def snapshot(store: PostingStore) -> tuple[list[BoardRow], list[PostingRow]]:
    return list(store.enabled_boards()), sorted(store.board_postings(BOARD.id), key=str)


def test_posting_ids_are_stable_and_distinct() -> None:
    assert posting_id("b1", "j1") == posting_id("b1", "j1")
    assert posting_id("b1", "j1") != posting_id("b2", "j1")
    assert posting_id("b1", "j1") != posting_id("b1", "j2")


def test_a_board_token_that_could_change_the_url_is_refused() -> None:
    with pytest.raises(ValidationError):
        BoardRow(id="b", company="x", ats="lever", board_token="../admin")


def test_boards_come_back_as_stored(make_store: MakeStore) -> None:
    polled = BOARD.model_copy(
        update={
            "id": board_id("ashby", "northwind"),
            "ats": "ashby",
            "board_token": "northwind",
            "etag": 'W/"v9"',
            "last_polled_at": NOW,
            "last_status": 429,
            "poll_interval": timedelta(hours=12),
            "failures": 2,
            "next_poll_after": LATER,
        }
    )
    off = BOARD.model_copy(
        update={"id": board_id("greenhouse", "off"), "ats": "greenhouse", "board_token": "off"}
    )
    off = off.model_copy(update={"enabled": False})
    store = make_store([BOARD, polled, off])
    assert sorted(store.enabled_boards(), key=lambda b: b.id) == sorted(
        [BOARD, polled], key=lambda b: b.id
    )


def test_a_poll_writes_the_board_and_inserts_new_postings(store: PostingStore) -> None:
    stored(store)
    saved = board(store)
    assert (saved.etag, saved.last_polled_at, saved.last_status) == ("e1", NOW, 200)
    row = posting(store)
    assert row == PostingRow(
        id=KEY,
        board_id=BOARD.id,
        first_seen_at=NOW,
        last_seen_at=NOW,
        **listed().model_dump(),
    )
    assert (row.status, row.missed_fetches, row.dispatched_hash) == ("open", 0, None)
    assert row.pending
    assert store.board_postings(BOARD.id) == [row]


def test_a_poll_keeps_the_back_off_and_clears_an_etag(store: PostingStore) -> None:
    stored(store)
    store.save_poll(poll(LATER, etag=None, last_status=503, failures=3, next_poll_after=LATER))
    saved = board(store)
    assert (saved.etag, saved.last_status, saved.failures) == (None, 503, 3)
    assert (saved.last_polled_at, saved.next_poll_after) == (LATER, LATER)


def test_an_edit_updates_the_listing_and_keeps_first_seen(store: PostingStore) -> None:
    stored(store)
    store.save_poll(poll(LATER, changed=(listed(content_hash="h2", title="Staff FDE"),)))
    row = posting(store)
    assert (row.content_hash, row.title) == ("h2", "Staff FDE")
    assert (row.first_seen_at, row.last_seen_at) == (NOW, LATER)
    assert len(store.board_postings(BOARD.id)) == 1


def test_a_poll_never_touches_the_assessment(store: PostingStore) -> None:
    stored(store)
    record = AssessmentRecord(
        posting_id=KEY, content_hash="h1", status="open", fit_score=81, fit_rationale="fits"
    )
    assert store.save_assessment(record)
    store.save_poll(poll(LATER, changed=(listed(content_hash="h2"),)))
    row = posting(store)
    assert (row.fit_score, row.fit_rationale, row.dispatched_hash) == (81, "fits", "h1")
    assert row.pending


def test_missing_twice_closes_an_open_posting_but_never_an_unsafe_one(
    make_store: MakeStore,
) -> None:
    store = stored(make_store([BOARD]))
    store.save_poll(poll(missed={"j1": 1}))
    assert (posting(store).status, posting(store).missed_fetches) == ("open", 1)
    store.save_poll(poll(missed={"j1": 2}))
    assert posting(store).status == "closed"
    assert not posting(store).pending

    unsafe = stored(make_store([BOARD]))
    unsafe.save_assessment(AssessmentRecord(posting_id=KEY, content_hash="h1", status="unsafe"))
    unsafe.save_poll(poll(missed={"j1": 2}))
    assert posting(unsafe).status == "unsafe"


def test_a_closed_posting_seen_again_reopens(store: PostingStore) -> None:
    stored(store)
    store.save_poll(poll(missed={"j1": 2}))
    store.save_poll(poll(LATER, seen=("j1",)))
    row = posting(store)
    assert (row.status, row.missed_fetches, row.last_seen_at) == ("open", 0, LATER)


def test_a_closed_posting_listed_again_with_new_content_reopens(store: PostingStore) -> None:
    stored(store)
    store.save_poll(poll(missed={"j1": 3}))
    store.save_poll(poll(LATER, changed=(listed(content_hash="h2"),)))
    row = posting(store)
    assert (row.status, row.missed_fetches, row.content_hash) == ("open", 0, "h2")


def test_an_unsafe_posting_seen_again_stays_unsafe(store: PostingStore) -> None:
    stored(store)
    store.save_assessment(AssessmentRecord(posting_id=KEY, content_hash="h1", status="unsafe"))
    store.save_poll(poll(LATER, seen=("j1",), changed=(listed("j2"),)))
    assert posting(store).status == "unsafe"
    assert posting(store, posting_id(BOARD.id, "j2")).status == "open"


def test_an_assessment_is_written_and_the_posting_stops_being_pending(
    store: PostingStore,
) -> None:
    stored(store)
    requirements = {"years": 5, "knockout_questions": ["Can you travel?"], "remote": True}
    record = AssessmentRecord(
        posting_id=KEY,
        content_hash="h1",
        status="open",
        requirements=requirements,
        fit_score=72,
        fit_rationale="Strong match on deployment work.",
    )
    assert store.save_assessment(record)
    row = posting(store)
    assert (row.requirements, row.fit_score, row.dispatched_hash) == (requirements, 72, "h1")
    assert row.fit_rationale == "Strong match on deployment work."
    assert not row.pending


def test_an_assessment_for_old_content_is_not_written(store: PostingStore) -> None:
    stored(store, content_hash="h2")
    old = AssessmentRecord(posting_id=KEY, content_hash="h1", status="open", fit_score=90)
    assert not store.save_assessment(old)
    assert posting(store).fit_score is None
    assert not store.mark_dispatched(KEY, "h1")
    assert not store.mark_dispatched("nope", "h2")
    absent = posting_id(BOARD.id, "never-listed")
    assert not store.mark_dispatched(absent, "h2")
    assert not store.save_assessment(old.model_copy(update={"posting_id": absent}))
    assert not store.save_assessment(old.model_copy(update={"posting_id": "nope"}))


def test_put_back_clears_only_the_dispatched_hash(store: PostingStore) -> None:
    stored(store)
    assert store.mark_dispatched(KEY, "h1")
    assert store.put_back(KEY, "h1")
    row = posting(store)
    assert (row.dispatched_hash, row.fit_score, row.status) == (None, None, "open")
    assert row.pending


def test_put_back_refuses_a_stale_or_missing_posting(store: PostingStore) -> None:
    stored(store)
    assert store.mark_dispatched(KEY, "h1")
    assert not store.put_back(KEY, "h0")
    assert not store.put_back(posting_id(BOARD.id, "missing"), "h1")
    assert not store.put_back("nope", "h1")
    assert posting(store).dispatched_hash == "h1"


def test_spend_adds_up_per_month(store: PostingStore) -> None:
    december, january = date(2026, 12, 1), date(2027, 1, 1)
    assert store.month_spend(december) == 0
    assert store.add_spend(december, 1_500, NOW) == 1_500
    assert store.add_spend(december, 2_250, NOW) == 3_750
    assert store.add_spend(january, 7, NOW) == 7
    assert (store.month_spend(december), store.month_spend(january)) == (3_750, 7)


def test_spend_cannot_go_down(store: PostingStore) -> None:
    with pytest.raises(ValueError, match="negative"):
        store.add_spend(date(2026, 12, 1), -1, NOW)


def test_mark_dispatched_sets_only_the_hash(store: PostingStore) -> None:
    stored(store)
    assert store.mark_dispatched(KEY, "h1")
    row = posting(store)
    assert (row.dispatched_hash, row.fit_score, row.status) == ("h1", None, "open")
    assert not row.pending


def test_an_assessment_never_reopens_a_closed_posting(store: PostingStore) -> None:
    stored(store)
    store.save_poll(poll(missed={"j1": 2}))
    record = AssessmentRecord(posting_id=KEY, content_hash="h1", status="open", fit_score=70)
    assert store.save_assessment(record)
    row = posting(store)
    assert (row.status, row.fit_score, row.dispatched_hash) == ("closed", 70, "h1")


def test_unknown_postings_and_boards_read_as_empty(store: PostingStore) -> None:
    assert store.get_posting(posting_id(BOARD.id, "never-listed")) is None
    assert store.get_posting("nope") is None
    assert store.board_postings(board_id("ashby", "unknown")) == []
    assert store.board_postings("nope") == []


def test_a_failed_save_changes_nothing(store: PostingStore) -> None:
    stored(store)
    before = snapshot(store)
    with pytest.raises(KeyError):
        store.save_poll(
            poll(LATER, etag="e2", changed=(listed("j2"),), seen=("j1",), missed={"gone": 1})
        )
    assert snapshot(store) == before


def test_a_poll_of_an_unknown_board_is_refused(store: PostingStore) -> None:
    for unknown in (board_id("ashby", "unknown"), "nope"):
        with pytest.raises(KeyError):
            store.save_poll(poll(board_id=unknown, changed=(listed(),)))
    assert store.board_postings(BOARD.id) == []
