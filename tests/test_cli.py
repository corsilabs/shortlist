"""The CLI reports results without echoing personal data."""

import json
from pathlib import Path

import pytest

from shortlist.cli import main


def test_valid_fact_sheet_exits_zero_with_counts(
    example_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    exit_code = main(["check-fact-sheet", str(example_path)])

    out = capsys.readouterr().out
    assert exit_code == 0
    assert "3 roles, 1 projects, 6 facts, 9 skills" in out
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
    assert out.count("ok ") == 5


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


TEMPLATES = Path(__file__).resolve().parent.parent / "templates"


def _report_args(example_path: Path, out: Path) -> list[str]:
    selection = TEMPLATES / "resume_selection.example.json"
    return ["report", str(selection), "--fact-sheet", str(example_path), "--out", str(out)]


def test_report_writes_both_files_and_prints_only_ids_and_terms(
    example_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    exit_code = main(
        [
            *_report_args(example_path, tmp_path),
            "--base",
            str(TEMPLATES / "resume_selection.base.example.json"),
            "--keywords",
            str(TEMPLATES / "posting_keywords.example.txt"),
        ]
    )

    out = capsys.readouterr().out
    assert exit_code == 0
    assert "bullets added (2): northwind-workshops, job-agent-arch" in out
    assert "keywords gaps (2): Kubernetes, SOC 2" in out
    # Fact text, employers and contact details stay in the files.
    assert "Ran 20+" not in out
    assert "Northwind" not in out
    assert "Jordan Avery" not in out
    assert "Ran 20+" in (tmp_path / "report.md").read_text(encoding="utf-8")
    report = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert [keyword["term"] for keyword in report["keywords"]["gaps"]] == ["Kubernetes", "SOC 2"]


def test_report_from_posting_text_alone_says_it_cannot_find_gaps(
    example_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    posting = tmp_path / "posting.txt"
    posting.write_text("We use Postgres and Kubernetes.", encoding="utf-8")

    exit_code = main([*_report_args(example_path, tmp_path), "--posting", str(posting)])

    out = capsys.readouterr().out
    assert exit_code == 0
    assert "diff  no base resume given" in out
    assert "keywords available but unused (1): Postgres" in out
    assert "keywords gaps (0)" in out
    assert "note  gaps need --keywords" in out


def test_report_refuses_a_base_that_fails_its_checks(
    example_path: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    base = tmp_path / "base.json"
    base.write_text('{"roles": []}', encoding="utf-8")

    exit_code = main([*_report_args(example_path, tmp_path), "--base", str(base)])

    assert exit_code == 1
    assert "must pass its checks first" in capsys.readouterr().err
    assert not (tmp_path / "report.json").exists()
