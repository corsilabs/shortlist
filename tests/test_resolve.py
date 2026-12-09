"""The resolver turns a selection into render input by copying from the fact sheet."""

import json
from pathlib import Path

import pytest

from shortlist.fact_sheet import FactSheet, FactSheetIndex, load_fact_sheet
from shortlist.rendering import format_span, resolve
from shortlist.selection import Selection

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def sheet() -> FactSheet:
    return load_fact_sheet(REPO_ROOT / "data" / "fact_sheet.example.yaml")


@pytest.fixture(scope="module")
def selection() -> Selection:
    path = REPO_ROOT / "templates" / "resume_selection.example.json"
    return Selection.model_validate(json.loads(path.read_text(encoding="utf-8")))


def test_example_selection_resolves_to_the_example_render_input(
    sheet: FactSheet, selection: Selection
) -> None:
    expected = json.loads(
        (REPO_ROOT / "templates" / "resume.example.json").read_text(encoding="utf-8")
    )

    render_input = resolve(selection, FactSheetIndex.build(sheet))

    assert render_input.model_dump(mode="json", exclude_none=True) == expected


def test_roles_print_newest_first_whatever_order_the_model_chose(
    sheet: FactSheet, selection: Selection
) -> None:
    reordered = selection.model_copy(update={"roles": tuple(reversed(selection.roles))})

    render_input = resolve(reordered, FactSheetIndex.build(sheet))

    assert [role.employer for role in render_input.roles] == ["Northwind Systems", "Tessel Labs"]


def test_bullet_without_rephrase_prints_the_canonical_text(
    sheet: FactSheet, selection: Selection
) -> None:
    render_input = resolve(selection, FactSheetIndex.build(sheet))

    assert render_input.roles[0].bullets[2] == sheet.roles[0].facts[2].text


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        ("2022-03", "present", "Mar 2022 - Present"),
        ("2019-06", "2022-02", "Jun 2019 - Feb 2022"),
        ("2021-12", None, "Dec 2021"),
        (None, "2022-02", None),
    ],
)
def test_format_span(start: str | None, end: str | None, expected: str | None) -> None:
    assert format_span(start, end) == expected
