"""Every hard check has at least one fixture that fails it, and only it.

Fixtures live in ``evals/fixtures/hard_checks`` so the eval suite (M6) can
reuse them. Each is a patch over a valid example; see the README there.
"""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from shortlist.fact_sheet import FactSheet, load_fact_sheet
from shortlist.selection import Selection
from shortlist.validation import (
    CheckResult,
    Status,
    validate_render_input,
    validate_selection,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURE_DIR = REPO_ROOT / "evals" / "fixtures" / "hard_checks"
FIXTURES = sorted(FIXTURE_DIR.glob("*.json"))
BASES = {
    "selection": REPO_ROOT / "templates" / "resume_selection.example.json",
    "render_input": REPO_ROOT / "templates" / "resume.example.json",
}
CHECKS_BUILT = {1, 2, 3, 4, 5, 6}


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _step(container: Any, key: str) -> Any:
    return container[int(key)] if isinstance(container, list) else container[key]


def apply_patch(document: Any, fixture: dict[str, Any]) -> Any:
    """Return a copy of ``document`` with the fixture's ``set`` and ``delete`` applied."""
    patched = copy.deepcopy(document)
    for path, value in fixture.get("set", {}).items():
        *parents, last = path.split("/")
        target = patched
        for key in parents:
            target = _step(target, key)
        if isinstance(target, list):
            target[int(last)] = value
        else:
            target[last] = value
    for path in fixture.get("delete", []):
        *parents, last = path.split("/")
        target = patched
        for key in parents:
            target = _step(target, key)
        del target[int(last) if isinstance(target, list) else last]
    return patched


@pytest.fixture(scope="module")
def sheet() -> FactSheet:
    return load_fact_sheet(REPO_ROOT / "data" / "fact_sheet.example.yaml")


@pytest.fixture(scope="module")
def valid_selection(sheet: FactSheet) -> Selection:
    report = validate_selection(read_json(BASES["selection"]), sheet)
    assert report.selection is not None
    return report.selection


def run_checks(
    fixture: dict[str, Any], sheet: FactSheet, selection: Selection
) -> list[CheckResult]:
    patched = apply_patch(read_json(BASES[fixture["target"]]), fixture)
    if fixture["target"] == "selection":
        return list(validate_selection(patched, sheet).results)
    return list(validate_render_input(patched, selection, sheet))


# --- the valid examples pass ------------------------------------------------


def test_example_selection_passes_checks_1_3_4_5(sheet: FactSheet) -> None:
    report = validate_selection(read_json(BASES["selection"]), sheet)

    assert [(result.check, result.status) for result in report.results] == [
        (1, Status.PASSED),
        (3, Status.PASSED),
        (4, Status.PASSED),
        (5, Status.PASSED),
    ]
    assert report.passed


def test_example_render_input_passes_checks_2_and_6(
    sheet: FactSheet, valid_selection: Selection
) -> None:
    results = validate_render_input(read_json(BASES["render_input"]), valid_selection, sheet)

    assert [(result.check, result.status) for result in results] == [
        (2, Status.PASSED),
        (6, Status.PASSED),
    ]


# --- each fixture fails exactly its own check -------------------------------


@pytest.mark.parametrize("path", FIXTURES, ids=lambda path: path.stem)
def test_fixture_fails_its_check_and_no_other(
    path: Path, sheet: FactSheet, valid_selection: Selection
) -> None:
    fixture = read_json(path)
    expected_check: int = fixture["expect"]["check"]

    results = run_checks(fixture, sheet, valid_selection)

    failed = {result.check: result for result in results if result.status is Status.FAILED}
    assert set(failed) == {expected_check}, [str(i) for r in failed.values() for i in r.issues]
    codes = sorted({issue.code for issue in failed[expected_check].issues})
    assert codes == fixture["expect"]["codes"]


def test_every_built_check_has_a_fixture() -> None:
    covered = {read_json(path)["expect"]["check"] for path in FIXTURES}

    assert covered == CHECKS_BUILT


def test_schema_failure_skips_the_checks_that_need_a_parsed_selection(sheet: FactSheet) -> None:
    report = validate_selection({"roles": []}, sheet)

    assert report.selection is None
    assert not report.passed
    assert [(result.check, result.status) for result in report.results] == [
        (1, Status.FAILED),
        (3, Status.SKIPPED),
        (4, Status.SKIPPED),
        (5, Status.SKIPPED),
    ]
