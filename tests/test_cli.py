"""The CLI reports results without echoing personal data."""

from pathlib import Path

import pytest

from shortlist.cli import main


def test_valid_fact_sheet_exits_zero_with_counts(
    example_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    exit_code = main(["check-fact-sheet", str(example_path)])

    out = capsys.readouterr().out
    assert exit_code == 0
    assert "2 roles, 1 projects, 6 facts, 9 skills" in out
    assert "Jordan Avery" not in out


def test_invalid_fact_sheet_exits_one_and_lists_issues(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text('version: "1"\n', encoding="utf-8")

    exit_code = main(["check-fact-sheet", str(path)])

    err = capsys.readouterr().err
    assert exit_code == 1
    assert "[schema]" in err


def test_valid_selection_exits_zero(example_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    selection = example_path.parent.parent / "templates" / "resume_selection.example.json"

    exit_code = main(["check-selection", str(selection), "--fact-sheet", str(example_path)])

    out = capsys.readouterr().out
    assert exit_code == 0
    assert out.count("ok ") == 4


def test_invalid_selection_exits_one_and_names_the_check(
    example_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "selection.json"
    path.write_text('{"roles": []}', encoding="utf-8")

    exit_code = main(["check-selection", str(path), "--fact-sheet", str(example_path)])

    out = capsys.readouterr().out
    assert exit_code == 1
    assert "FAIL  check 1" in out
    assert "skip  check 3" in out
