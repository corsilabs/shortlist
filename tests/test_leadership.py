"""Leadership entries: declared on the fact sheet, chosen by ID, copied by code."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from shortlist.errors import FactSheetError
from shortlist.fact_sheet import FactSheet, FactSheetIndex, parse_fact_sheet
from shortlist.rendering import lay_out, resolve
from shortlist.rendering.layout import Kind
from shortlist.selection import Selection
from shortlist.validation import Status, validate_render_input, validate_selection

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
LEAD = "mentor-lead"
LEAD_TEXT = "Volunteer mentor lead, Code for Austin"


@pytest.fixture
def raw_selection() -> dict[str, Any]:
    raw: dict[str, Any] = json.loads(
        (TEMPLATES / "resume_selection.example.json").read_text(encoding="utf-8")
    )
    return raw


def _sheet(example_raw: dict[str, Any], *, marked: bool = False) -> FactSheet:
    raw = copy.deepcopy(example_raw)
    raw["leadership"][0]["must_include"] = marked
    return parse_fact_sheet(raw)


def _issues(selection: dict[str, Any], sheet: FactSheet, check: int) -> list[tuple[str, str]]:
    report = validate_selection(selection, sheet)
    found = next(result for result in report.results if result.check == check)
    return [(issue.code, issue.path) for issue in found.issues]


def test_the_example_fact_sheet_declares_a_leadership_entry(example_raw: dict[str, Any]) -> None:
    sheet = _sheet(example_raw)
    assert [(entry.id, entry.text) for entry in sheet.leadership] == [(LEAD, LEAD_TEXT)]


def test_duplicate_leadership_id_is_rejected(example_raw: dict[str, Any]) -> None:
    example_raw["leadership"].append({"id": LEAD, "text": "Another"})
    with pytest.raises(FactSheetError) as caught:
        parse_fact_sheet(example_raw)
    assert [(issue.code, issue.path) for issue in caught.value.issues] == [
        ("duplicate-id", "leadership/1/id")
    ]


def test_check_1_rejects_an_unknown_or_repeated_leadership_id(
    example_raw: dict[str, Any], raw_selection: dict[str, Any]
) -> None:
    raw_selection["leadership_ids"] = [LEAD, "club-president", LEAD]
    assert _issues(raw_selection, _sheet(example_raw), 1) == [
        ("unknown-leadership", "leadership_ids/1"),
        ("duplicate-selection", "leadership_ids/2"),
    ]


def test_check_13_fails_when_a_marked_leadership_entry_is_left_out(
    example_raw: dict[str, Any], raw_selection: dict[str, Any]
) -> None:
    sheet = _sheet(example_raw, marked=True)
    assert _issues(raw_selection, sheet, 13) == [("must-include-missing", "leadership_ids")]

    raw_selection["leadership_ids"] = [LEAD]
    assert _issues(raw_selection, sheet, 13) == []


def test_leadership_text_is_copied_from_the_fact_sheet_and_check_6_holds_it(
    example_raw: dict[str, Any], raw_selection: dict[str, Any]
) -> None:
    sheet = _sheet(example_raw)
    raw_selection["leadership_ids"] = [LEAD]
    selection = Selection.model_validate(raw_selection)

    resume = resolve(selection, FactSheetIndex.build(sheet))
    assert resume.leadership == (LEAD_TEXT,)

    tampered = resume.model_dump(mode="json", exclude_none=True)
    tampered["leadership"] = ["President, Code for Austin"]
    check_6 = validate_render_input(tampered, selection, sheet)[1]
    assert check_6.status is Status.FAILED
    assert [issue.code for issue in check_6.issues] == ["leadership-mismatch"]


def test_leadership_prints_between_certifications_and_interests(
    example_raw: dict[str, Any], raw_selection: dict[str, Any]
) -> None:
    raw_selection["leadership_ids"] = [LEAD]
    resume = resolve(
        Selection.model_validate(raw_selection), FactSheetIndex.build(_sheet(example_raw))
    )

    blocks = lay_out(resume).blocks
    assert [b.text for b in blocks if b.kind is Kind.SECTION][-1] == (
        "CERTIFICATIONS, LEADERSHIP & INTERESTS"
    )
    assert [b.label for b in blocks[-3:]] == ["Certifications", "Leadership", "Interests"]
    assert blocks[-2].text == LEAD_TEXT

    without_certifications = resume.model_copy(update={"certifications": ()})
    closing = lay_out(without_certifications).blocks
    assert [b.text for b in closing if b.kind is Kind.SECTION][-1] == "LEADERSHIP & INTERESTS"
