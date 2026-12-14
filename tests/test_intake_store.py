"""The in-memory store keeps the same rules the Data API adapter must keep."""

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from shortlist.intake import (
    AssessmentRecord,
    BoardRow,
    InMemoryStore,
    ListedPosting,
    PollRecord,
    posting_id,
)

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
BOARD = BoardRow(id="b1", company="Contoso Analytics", ats="lever", board_token="contoso")


def listed(external_id: str = "j1", content_hash: str = "h1") -> ListedPosting:
    return ListedPosting(
        external_id=external_id,
        company="Contoso Analytics",
        title="Forward Deployed Engineer",
        location="Remote",
        apply_url=f"https://jobs.lever.co/contoso/{external_id}",
        content_hash=content_hash,
    )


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


def stored(store: InMemoryStore, content_hash: str = "h1") -> InMemoryStore:
    store.save_poll(poll(changed=(listed(content_hash=content_hash),)))
    return store


KEY = posting_id(BOARD.id, "j1")


def test_posting_ids_are_stable_and_distinct() -> None:
    assert posting_id("b1", "j1") == posting_id("b1", "j1")
    assert posting_id("b1", "j1") != posting_id("b2", "j1")
    assert posting_id("b1", "j1") != posting_id("b1", "j2")


def test_a_board_token_that_could_change_the_url_is_refused() -> None:
    with pytest.raises(ValidationError):
        BoardRow(id="b", company="x", ats="lever", board_token="../admin")


def test_a_poll_writes_the_board_and_inserts_new_postings() -> None:
    store = stored(InMemoryStore([BOARD]))
    board = store.boards[BOARD.id]
    assert (board.etag, board.last_polled_at, board.last_status) == ("e1", NOW, 200)
    row = store.postings[KEY]
    assert (row.status, row.missed_fetches, row.dispatched_hash) == ("open", 0, None)
    assert row.first_seen_at == row.last_seen_at == NOW
    assert row.pending


def test_an_edit_updates_the_listing_and_keeps_first_seen() -> None:
    store = stored(InMemoryStore([BOARD]))
    later = NOW + timedelta(hours=6)
    store.save_poll(poll(later, changed=(listed(content_hash="h2"),)))
    row = store.postings[KEY]
    assert (row.content_hash, row.first_seen_at, row.last_seen_at) == ("h2", NOW, later)
    assert len(store.postings) == 1


def test_missing_twice_closes_an_open_posting_but_never_an_unsafe_one() -> None:
    store = stored(InMemoryStore([BOARD]))
    store.save_poll(poll(missed={"j1": 1}))
    assert store.postings[KEY].status == "open"
    store.save_poll(poll(missed={"j1": 2}))
    assert store.postings[KEY].status == "closed"

    unsafe = stored(InMemoryStore([BOARD]))
    unsafe.save_assessment(AssessmentRecord(posting_id=KEY, content_hash="h1", status="unsafe"))
    unsafe.save_poll(poll(missed={"j1": 2}))
    assert unsafe.postings[KEY].status == "unsafe"


def test_a_closed_posting_seen_again_reopens() -> None:
    store = stored(InMemoryStore([BOARD]))
    store.save_poll(poll(missed={"j1": 2}))
    store.save_poll(poll(seen=("j1",)))
    assert (store.postings[KEY].status, store.postings[KEY].missed_fetches) == ("open", 0)


def test_an_assessment_for_old_content_is_not_written() -> None:
    store = stored(InMemoryStore([BOARD]), content_hash="h2")
    old = AssessmentRecord(posting_id=KEY, content_hash="h1", status="open", fit_score=90)
    assert not store.save_assessment(old)
    assert store.postings[KEY].fit_score is None
    assert not store.mark_dispatched(KEY, "h1")
    assert not store.mark_dispatched("nope", "h2")


def test_an_assessment_never_reopens_a_closed_posting() -> None:
    store = stored(InMemoryStore([BOARD]))
    store.save_poll(poll(missed={"j1": 2}))
    record = AssessmentRecord(posting_id=KEY, content_hash="h1", status="open", fit_score=70)
    assert store.save_assessment(record)
    row = store.postings[KEY]
    assert (row.status, row.fit_score, row.dispatched_hash) == ("closed", 70, "h1")


def test_a_failed_save_changes_nothing() -> None:
    store = stored(InMemoryStore([BOARD]))
    before = (dict(store.boards), dict(store.postings))
    with pytest.raises(KeyError):
        store.save_poll(poll(NOW + timedelta(hours=6), etag="e2", seen=("unknown",)))
    assert (store.boards, store.postings) == before
