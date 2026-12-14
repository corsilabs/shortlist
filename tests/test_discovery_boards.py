"""Parsing Greenhouse, Lever and Ashby board payloads into postings."""

import json
from pathlib import Path
from typing import get_args

import pytest
from pydantic import ValidationError

from shortlist.discovery.ats import ADAPTERS
from shortlist.discovery.boards import (
    Ats,
    Board,
    BoardParseError,
    Posting,
    board_url,
    parse_board,
)

FIXTURES = Path(__file__).parent / "fixtures" / "boards"

GREENHOUSE = Board(ats="greenhouse", token="northwindrobotics", company="Northwind Robotics")
LEVER = Board(ats="lever", token="contosoanalytics", company="Contoso Analytics")
ASHBY = Board(ats="ashby", token="fabrikamai", company="Fabrikam AI")


def fixture(name: str) -> bytes:
    return (FIXTURES / f"{name}.json").read_bytes()


def test_board_urls_follow_each_public_api() -> None:
    assert board_url(GREENHOUSE) == (
        "https://boards-api.greenhouse.io/v1/boards/northwindrobotics/jobs"
    )
    assert board_url(LEVER) == "https://api.lever.co/v0/postings/contosoanalytics?mode=json"
    assert board_url(ASHBY) == (
        "https://api.ashbyhq.com/posting-api/job-board/fabrikamai?includeCompensation=true"
    )


@pytest.mark.parametrize("token", ["", "a/b", "a?b=c", "../x", "a b", "x" * 101, "-lead"])
def test_board_token_cannot_change_the_url(token: str) -> None:
    with pytest.raises(ValidationError):
        Board(ats="lever", token=token, company="Contoso Analytics")


def test_greenhouse_postings() -> None:
    postings = parse_board(GREENHOUSE, fixture("greenhouse"))
    assert [p.external_id for p in postings] == ["7001001", "7001002"]
    first = postings[0]
    assert first == Posting(
        ats="greenhouse",
        board_token="northwindrobotics",
        external_id="7001001",
        title="Forward Deployed Engineer",
        location="Austin, TX",
        apply_url="https://job-boards.greenhouse.io/northwindrobotics/jobs/7001001",
        updated_at="2026-12-01T09:30:00-05:00",
        description=None,
    )


def test_lever_postings() -> None:
    postings = parse_board(LEVER, fixture("lever"))
    assert [p.title for p in postings] == [
        "Deployment Strategist",
        "Software Engineer, Integrations",
    ]
    first, second = postings
    assert first.location == "New York, NY"
    assert second.location is None
    assert first.apply_url.endswith("/apply")
    assert first.description == "Work with customers to deploy the platform."
    assert first.updated_at is None


def test_ashby_skips_unlisted_jobs() -> None:
    postings = parse_board(ASHBY, fixture("ashby"))
    assert [p.external_id for p in postings] == ["a1c2e3f4-0000-4000-8000-000000002001"]
    assert postings[0].location == "Washington, DC"
    assert postings[0].description == "Deploy models inside agency networks."


@pytest.mark.parametrize(
    ("board", "body"),
    [
        (GREENHOUSE, b"not json"),
        (GREENHOUSE, b"[]"),
        (GREENHOUSE, b'{"jobs": [{"id": 1}]}'),
        (LEVER, b'{"jobs": []}'),
        (ASHBY, b'{"jobs": [{"id": "x", "title": "T", "isListed": true}]}'),
    ],
)
def test_malformed_payloads_raise(board: Board, body: bytes) -> None:
    with pytest.raises(BoardParseError):
        parse_board(board, body)


def test_apply_urls_must_be_https() -> None:
    raw = json.loads(fixture("lever"))
    raw[0]["applyUrl"] = "javascript:alert(1)"
    with pytest.raises(BoardParseError):
        parse_board(LEVER, json.dumps(raw).encode())


def test_content_hash_is_stable_and_tracks_content() -> None:
    first = parse_board(LEVER, fixture("lever"))[0]
    again = parse_board(LEVER, fixture("lever"))[0]
    assert first.content_hash == again.content_hash
    assert len(first.content_hash) == 64
    edited = first.model_copy(update={"description": "Now with travel."})
    assert edited.content_hash != first.content_hash


def test_every_ats_has_exactly_one_adapter() -> None:
    assert set(ADAPTERS) == set(get_args(Ats))
    for name, adapter in ADAPTERS.items():
        assert adapter.name == name


@pytest.mark.parametrize("board", [GREENHOUSE, LEVER, ASHBY])
def test_each_adapter_owns_its_url_and_parser(board: Board) -> None:
    adapter = ADAPTERS[board.ats]
    assert board_url(board) == adapter.url(board.token)
    raw = json.loads(fixture(board.ats))
    assert parse_board(board, fixture(board.ats)) == adapter.parse(board, raw)
