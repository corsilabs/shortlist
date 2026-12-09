"""The fact sheet is the single source of truth, so a bad one must never load.

Each rejection test breaks the valid example in exactly one way and asserts the
loader reports that one problem, by code and by path.
"""

from pathlib import Path
from typing import Any

import pytest

from shortlist.errors import FactSheetError
from shortlist.fact_sheet import FactSheet, load_fact_sheet, parse_fact_sheet


def issue_codes(raw: dict[str, Any]) -> list[tuple[str, str]]:
    with pytest.raises(FactSheetError) as caught:
        parse_fact_sheet(raw)
    return [(issue.code, issue.path) for issue in caught.value.issues]


# --- the valid example ------------------------------------------------------


def test_example_loads_with_typed_access(example_path: Path) -> None:
    sheet = load_fact_sheet(example_path)

    assert isinstance(sheet, FactSheet)
    assert sheet.basics.name == "Jordan Avery"
    assert [role.id for role in sheet.roles] == ["northwind-sa", "northwind-se", "tessel-swe"]
    assert sheet.roles[0].end == "present"
    assert sheet.roles[0].facts[0].metrics == ("6-week", "31%")


def test_facts_are_found_under_roles_and_projects(example_path: Path) -> None:
    sheet = load_fact_sheet(example_path)

    owners = {fact.id: owner_id for owner_id, fact in sheet.iter_facts()}

    assert owners["tessel-latency"] == "tessel-swe"
    assert owners["job-agent-arch"] == "job-agent"
    assert len(owners) == 6


def test_loaded_sheet_is_immutable(example_path: Path) -> None:
    sheet = load_fact_sheet(example_path)

    with pytest.raises(Exception, match="frozen"):
        sheet.basics.name = "Someone Else"  # type: ignore[misc]


# --- the file itself --------------------------------------------------------


def test_missing_file_is_reported(tmp_path: Path) -> None:
    with pytest.raises(FactSheetError) as caught:
        load_fact_sheet(tmp_path / "absent.yaml")

    assert [issue.code for issue in caught.value.issues] == ["file"]


def test_malformed_yaml_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "broken.yaml"
    path.write_text("version: [unclosed\n", encoding="utf-8")

    with pytest.raises(FactSheetError) as caught:
        load_fact_sheet(path)

    assert [issue.code for issue in caught.value.issues] == ["yaml"]


def test_duplicate_yaml_key_is_rejected(tmp_path: Path) -> None:
    # Plain YAML keeps the last value silently. For a source of truth that
    # would let one title or date quietly replace another.
    path = tmp_path / "dupe.yaml"
    path.write_text('version: "1"\nversion: "2"\n', encoding="utf-8")

    with pytest.raises(FactSheetError) as caught:
        load_fact_sheet(path)

    assert [issue.code for issue in caught.value.issues] == ["yaml"]
    assert "duplicate key" in caught.value.issues[0].message


# --- the schema contract ----------------------------------------------------


def test_unknown_field_is_rejected(example_raw: dict[str, Any]) -> None:
    example_raw["roles"][0]["salary"] = "a lot"

    assert issue_codes(example_raw) == [("schema", "roles/0")]


def test_missing_required_field_is_rejected(example_raw: dict[str, Any]) -> None:
    del example_raw["basics"]["email"]

    assert issue_codes(example_raw) == [("schema", "basics")]


def test_bad_date_format_is_rejected(example_raw: dict[str, Any]) -> None:
    example_raw["roles"][0]["start"] = "March 2022"

    assert issue_codes(example_raw) == [("schema", "roles/0/start")]


def test_non_mapping_document_is_rejected() -> None:
    with pytest.raises(FactSheetError) as caught:
        parse_fact_sheet(["not", "a", "mapping"])

    assert caught.value.issues[0].code == "schema"


# --- rules the schema cannot express ---------------------------------------


def test_duplicate_interest_id_is_rejected(example_raw: dict[str, Any]) -> None:
    example_raw["interests"][1]["id"] = example_raw["interests"][0]["id"]
    assert issue_codes(example_raw) == [("duplicate-id", "interests/1/id")]


def test_duplicate_fact_id_across_roles_is_rejected(example_raw: dict[str, Any]) -> None:
    # Approved resumes reference fact IDs, so an ID must name exactly one fact.
    example_raw["roles"][1]["facts"][0]["id"] = "northwind-rag-pilot"

    assert issue_codes(example_raw) == [("duplicate-id", "roles/1/facts/0/id")]


def test_duplicate_skill_id_is_rejected(example_raw: dict[str, Any]) -> None:
    example_raw["skills"][1]["id"] = "aws"

    assert ("duplicate-id", "skills/1/id") in issue_codes(example_raw)


def test_duplicate_role_id_is_rejected(example_raw: dict[str, Any]) -> None:
    example_raw["roles"][1]["id"] = "northwind-sa"

    assert issue_codes(example_raw) == [("duplicate-id", "roles/1/id")]


def test_fact_citing_unknown_skill_is_rejected(example_raw: dict[str, Any]) -> None:
    example_raw["roles"][0]["facts"][0]["skills"].append("kubernetes")

    assert issue_codes(example_raw) == [("unknown-skill", "roles/0/facts/0/skills/4")]


def test_metric_missing_from_text_is_rejected(example_raw: dict[str, Any]) -> None:
    # Hard check 3 requires rephrases to keep every metric verbatim. That only
    # works if each declared metric is really in the canonical text.
    example_raw["roles"][0]["facts"][0]["metrics"] = ["6-week", "35%"]

    assert issue_codes(example_raw) == [("metric-not-in-text", "roles/0/facts/0/metrics/1")]


def test_role_ending_before_it_starts_is_rejected(example_raw: dict[str, Any]) -> None:
    example_raw["roles"][1]["end"] = "2019-01"

    assert issue_codes(example_raw) == [("date-order", "roles/1/end")]


def test_skill_last_used_before_first_used_is_rejected(example_raw: dict[str, Any]) -> None:
    example_raw["skills"][0]["last_used"] = "2018-01"

    assert issue_codes(example_raw) == [("date-order", "skills/0/last_used")]


def test_all_problems_are_reported_together(example_raw: dict[str, Any]) -> None:
    # The owner fixes a fact sheet by hand; one pass should show everything.
    example_raw["roles"][0]["facts"][0]["skills"] = ["kubernetes"]
    example_raw["roles"][1]["end"] = "2019-01"

    assert issue_codes(example_raw) == [
        ("unknown-skill", "roles/0/facts/0/skills/0"),
        ("date-order", "roles/1/end"),
    ]


def test_error_message_lists_every_issue(example_raw: dict[str, Any]) -> None:
    example_raw["roles"][1]["end"] = "2019-01"

    with pytest.raises(FactSheetError) as caught:
        parse_fact_sheet(example_raw)

    assert "roles/1/end" in str(caught.value)
    assert "date-order" in str(caught.value)
