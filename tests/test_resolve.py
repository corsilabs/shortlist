"""The resolver turns a selection into render input by copying from the fact sheet."""

import json
from pathlib import Path
from typing import Any

import pytest

from shortlist.fact_sheet import FactSheet, FactSheetIndex, load_fact_sheet, parse_fact_sheet
from shortlist.rendering import format_span, resolve
from shortlist.selection import Selection

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def sheet() -> FactSheet:
    return load_fact_sheet(REPO_ROOT / "data" / "fact_sheet.example.yaml")


def index_of(sheet: FactSheet) -> FactSheetIndex:
    return FactSheetIndex.build(sheet)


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

    assert render_input.roles[0].bullets[2] == index_of(sheet).facts["northwind-workshops"].text


def test_roles_at_one_employer_print_as_one_block_with_every_title_and_its_dates(
    sheet: FactSheet, selection: Selection
) -> None:
    block = resolve(selection, index_of(sheet)).roles[0]

    assert block.employer == "Northwind Systems"
    assert block.location == "Austin, TX"
    assert [(position.title, position.dates) for position in block.positions] == [
        ("Senior Solutions Engineer", "Jul 2023 - Present"),
        ("Solutions Engineer", "Mar 2022 - Jun 2023"),
    ]


def test_a_bullet_from_an_earlier_title_can_lead_the_employer_block(
    sheet: FactSheet, selection: Selection
) -> None:
    northwind, *rest = selection.roles
    early_first = northwind.model_copy(update={"bullets": tuple(reversed(northwind.bullets))})
    reordered = selection.model_copy(update={"roles": (early_first, *rest)})

    block = resolve(reordered, index_of(sheet)).roles[0]

    assert block.bullets[0] == index_of(sheet).facts["northwind-workshops"].text
    assert len(block.positions) == 2


def test_every_title_is_listed_even_when_all_bullets_come_from_one(
    sheet: FactSheet, selection: Selection
) -> None:
    northwind, *rest = selection.roles
    senior_only = northwind.model_copy(update={"bullets": northwind.bullets[:2]})
    trimmed = selection.model_copy(update={"roles": (senior_only, *rest)})

    block = resolve(trimmed, index_of(sheet)).roles[0]

    assert [position.title for position in block.positions] == [
        "Senior Solutions Engineer",
        "Solutions Engineer",
    ]


def test_naming_the_earlier_role_gives_the_same_block(
    sheet: FactSheet, selection: Selection
) -> None:
    northwind, *rest = selection.roles
    via_earlier = northwind.model_copy(update={"role_id": "northwind-se"})
    renamed = selection.model_copy(update={"roles": (via_earlier, *rest)})

    assert resolve(renamed, index_of(sheet)) == resolve(selection, index_of(sheet))


def test_positions_in_different_places_each_carry_their_location(
    example_raw: dict[str, Any], selection: Selection
) -> None:
    example_raw["roles"][1]["location"] = "Denver, CO"
    moved = parse_fact_sheet(example_raw)

    block = resolve(selection, index_of(moved)).roles[0]

    assert block.location is None
    assert [position.location for position in block.positions] == ["Austin, TX", "Denver, CO"]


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


def test_a_must_include_interest_prints_last_whatever_order_the_selection_gives(
    sheet: FactSheet, selection: Selection
) -> None:
    marked = tuple(
        interest.model_copy(update={"must_include": interest.id == "chess"})
        for interest in sheet.interests
    )
    index = index_of(sheet.model_copy(update={"interests": marked}))
    chosen = selection.model_copy(update={"interest_ids": ("chess", "sourdough", "trail-running")})

    assert resolve(chosen, index).interests == ("Sourdough baking", "Trail running", "Chess")
