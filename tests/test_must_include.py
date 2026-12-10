"""Hard check 13: entries the owner marked ``must_include`` are on every resume."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from shortlist.fact_sheet import FactSheet, parse_fact_sheet
from shortlist.validation import Status, validate_selection

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"


@pytest.fixture
def selection() -> dict[str, Any]:
    raw: dict[str, Any] = json.loads(
        (TEMPLATES / "resume_selection.example.json").read_text(encoding="utf-8")
    )
    return raw


def _sheet(
    example_raw: dict[str, Any], *, interest: str | None = None, fact: str | None = None
) -> FactSheet:
    raw = copy.deepcopy(example_raw)
    for entry in raw["interests"]:
        if entry["id"] == interest:
            entry["must_include"] = True
    for role in raw["roles"]:
        for item in role["facts"]:
            if item["id"] == fact:
                item["must_include"] = True
    return parse_fact_sheet(raw)


def _check_13(selection: dict[str, Any], sheet: FactSheet) -> tuple[Status, list[str]]:
    report = validate_selection(selection, sheet)
    check = next(check for check in report.results if check.check == 13)
    return check.status, [f"{issue.code} {issue.message}" for issue in check.issues]


def test_passes_when_nothing_is_marked(
    example_raw: dict[str, Any], selection: dict[str, Any]
) -> None:
    assert _check_13(selection, _sheet(example_raw)) == (Status.PASSED, [])


def test_a_marked_interest_left_out_fails(
    example_raw: dict[str, Any], selection: dict[str, Any]
) -> None:
    marked = selection["interest_ids"][0]
    selection["interest_ids"] = selection["interest_ids"][1:]

    status, issues = _check_13(selection, _sheet(example_raw, interest=marked))

    assert status is Status.FAILED
    assert issues == [f"must-include-missing interest {marked!r} is marked must_include"]


def test_a_marked_interest_that_is_selected_passes(
    example_raw: dict[str, Any], selection: dict[str, Any]
) -> None:
    marked = selection["interest_ids"][0]

    assert _check_13(selection, _sheet(example_raw, interest=marked))[0] is Status.PASSED


def test_a_marked_fact_left_out_fails(
    example_raw: dict[str, Any], selection: dict[str, Any]
) -> None:
    dropped = selection["roles"][0]["bullets"].pop()["fact_id"]

    status, issues = _check_13(selection, _sheet(example_raw, fact=dropped))

    assert status is Status.FAILED
    assert issues == [f"must-include-missing fact {dropped!r} is marked must_include"]


def test_a_summary_citation_does_not_count_as_including_a_fact(
    example_raw: dict[str, Any], selection: dict[str, Any]
) -> None:
    cited = selection["summary"][0]["fact_ids"][0]
    for block in selection["roles"]:
        block["bullets"] = [b for b in block["bullets"] if b["fact_id"] != cited]

    assert _check_13(selection, _sheet(example_raw, fact=cited))[0] is Status.FAILED


def test_a_marked_skill_left_out_fails(
    example_raw: dict[str, Any], selection: dict[str, Any]
) -> None:
    dropped = selection["skills"].pop()["skill_id"]
    raw = copy.deepcopy(example_raw)
    for skill in raw["skills"]:
        if skill["id"] == dropped:
            skill["must_include"] = True

    status, issues = _check_13(selection, parse_fact_sheet(raw))

    assert status is Status.FAILED
    assert issues == [f"must-include-missing skill {dropped!r} is marked must_include"]
