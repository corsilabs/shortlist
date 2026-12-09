"""Skills that share a ``group`` print together, as in "AWS (Lambda, Step Functions)"."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from shortlist.fact_sheet import FactSheetIndex, parse_fact_sheet
from shortlist.rendering import resolve
from shortlist.selection import Selection

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
GROUPED = {"lambda": "Lambda", "step-functions": "Step Functions"}


@pytest.fixture
def index(example_raw: dict[str, Any]) -> FactSheetIndex:
    raw = copy.deepcopy(example_raw)
    for skill in raw["skills"]:
        if skill["id"] in GROUPED:
            skill["group"] = "AWS"
            skill["group_label"] = GROUPED[skill["id"]]
    return FactSheetIndex.build(parse_fact_sheet(raw))


def _cloud_line(index: FactSheetIndex, skill_ids: list[str | dict[str, str]]) -> tuple[str, ...]:
    raw = json.loads((TEMPLATES / "resume_selection.example.json").read_text(encoding="utf-8"))
    raw["skills"] = [{"skill_id": s} if isinstance(s, str) else s for s in skill_ids]
    resume = resolve(Selection.model_validate(raw), index)
    return next(group.items for group in resume.skills if group.category == "Cloud")


def test_skills_sharing_a_group_print_as_one_item(index: FactSheetIndex) -> None:
    line = _cloud_line(index, ["lambda", "terraform", "step-functions"])

    # The group sits where its first skill was chosen.
    assert line == ("AWS (Lambda, Step Functions)", "Terraform")


def test_a_group_with_one_chosen_skill_prints_the_plain_name(index: FactSheetIndex) -> None:
    assert _cloud_line(index, ["terraform", "lambda"]) == ("Terraform", "AWS Lambda")


def test_a_lone_grouped_skill_keeps_its_display_name(index: FactSheetIndex) -> None:
    line = _cloud_line(index, [{"skill_id": "lambda", "display_as": "Lambda"}])

    assert line == ("Lambda",)


def test_an_ungrouped_sheet_prints_as_before(example_raw: dict[str, Any]) -> None:
    plain = FactSheetIndex.build(parse_fact_sheet(example_raw))

    assert _cloud_line(plain, ["lambda", "step-functions"]) == ("AWS Lambda", "AWS Step Functions")
