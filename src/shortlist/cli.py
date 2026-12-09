"""Command-line entry point for local use.

    shortlist check-fact-sheet data/private/fact_sheet.yaml
    shortlist check-selection selection.json --fact-sheet data/private/fact_sheet.yaml
    shortlist render selection.json --fact-sheet data/private/fact_sheet.yaml --out out/

``render`` runs the selection checks, writes resume.docx, resume.pdf and resume.json (the
render input), then runs the file checks on what it wrote. Pass earlier resume.json files
with ``--approved`` to compare titles and dates against resumes already approved.

Output is limited to counts and issue locations. Fact text and contact details
are never printed, so the output is safe to paste into a chat or a log.
"""

import argparse
import hashlib
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from shortlist.errors import FactSheetError, RenderError
from shortlist.fact_sheet import FactSheet, FactSheetIndex, load_fact_sheet
from shortlist.rendering import RenderInput, canonical_json, render_docx, render_pdf, resolve
from shortlist.validation import (
    DEFAULT_MAX_PAGES,
    CheckResult,
    RenderedFiles,
    SelectionReport,
    Status,
    validate_files,
    validate_selection,
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="shortlist")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check-fact-sheet", help="validate a fact sheet file")
    check.add_argument("path", type=Path)
    select = commands.add_parser(
        "check-selection", help="run hard checks 1, 3, 4 and 5 on a resume selection"
    )
    select.add_argument("path", type=Path)
    select.add_argument("--fact-sheet", type=Path, required=True)
    render = commands.add_parser(
        "render", help="check a resume selection, write the resume files, then check the files"
    )
    render.add_argument("path", type=Path)
    render.add_argument("--fact-sheet", type=Path, required=True)
    render.add_argument("--out", type=Path, required=True, help="directory to write into")
    render.add_argument("--max-pages", type=int, default=DEFAULT_MAX_PAGES)
    render.add_argument(
        "--approved",
        type=Path,
        nargs="*",
        default=[],
        metavar="RESUME_JSON",
        help="resume.json files from resumes already approved (hard check 7)",
    )
    args = parser.parse_args(argv)

    if args.command == "check-selection":
        return _check_selection(args.path, args.fact_sheet)
    if args.command == "render":
        return _render(args.path, args.fact_sheet, args.out, args.max_pages, args.approved)
    return _check_fact_sheet(args.path)


def _check_fact_sheet(path: Path) -> int:
    try:
        sheet = load_fact_sheet(path)
    except FactSheetError as error:
        print(f"FAIL  {path}: {len(error.issues)} issue(s)", file=sys.stderr)
        for issue in error.issues:
            print(f"  {issue}", file=sys.stderr)
        return 1

    fact_count = sum(1 for _ in sheet.iter_facts())
    print(
        f"ok    {path}: version {sheet.version}, {len(sheet.roles)} roles, "
        f"{len(sheet.projects)} projects, {fact_count} facts, {len(sheet.skills)} skills"
    )
    return 0


def _check_selection(path: Path, fact_sheet_path: Path) -> int:
    checked = _run_selection_checks(path, fact_sheet_path)
    if checked is None:
        return 1
    _, report = checked
    _print_results(report.results)
    return 0 if report.passed else 1


def _render(
    path: Path, fact_sheet_path: Path, out_dir: Path, max_pages: int, approved_paths: list[Path]
) -> int:
    checked = _run_selection_checks(path, fact_sheet_path)
    if checked is None:
        return 1
    sheet, report = checked
    _print_results(report.results)
    if report.selection is None or not report.passed:
        print("FAIL  not rendered: the selection must pass its checks first", file=sys.stderr)
        return 1

    try:
        approved = [
            RenderInput.model_validate_json(approved_path.read_text(encoding="utf-8"))
            for approved_path in approved_paths
        ]
    except (OSError, ValueError) as error:
        print(f"FAIL  cannot read an --approved file ({type(error).__name__})", file=sys.stderr)
        return 1

    resume = resolve(report.selection, FactSheetIndex.build(sheet))
    try:
        files = RenderedFiles(pdf=render_pdf(resume), docx=render_docx(resume))
    except RenderError as error:
        print(f"FAIL  {error}", file=sys.stderr)
        return 1

    # The files are written even when a file check fails, so a failing draft can be opened
    # and looked at. The exit code and the FAIL lines say it must not be sent.
    out_dir.mkdir(parents=True, exist_ok=True)
    written = {
        "resume.docx": files.docx,
        "resume.pdf": files.pdf,
        "resume.json": canonical_json(resume),
    }
    for name, content in written.items():
        (out_dir / name).write_bytes(content)

    results = validate_files(files, resume, approved=approved, max_pages=max_pages)
    _print_results(results)
    if not approved:
        print("note  check 7 compared against no approved resumes (none given with --approved)")
    for name, content in written.items():
        digest = hashlib.sha256(content).hexdigest()
        print(f"wrote {out_dir / name}: {len(content)} bytes, sha256 {digest}")
    if any(check.status is not Status.PASSED for check in results):
        print("FAIL  the files did not pass every check; do not send them", file=sys.stderr)
        return 1
    return 0


def _run_selection_checks(
    path: Path, fact_sheet_path: Path
) -> tuple[FactSheet, SelectionReport] | None:
    """Load both files and run the selection checks, or report why that was not possible."""
    try:
        sheet = load_fact_sheet(fact_sheet_path)
    except FactSheetError as error:
        print(f"FAIL  {fact_sheet_path}: {len(error.issues)} issue(s)", file=sys.stderr)
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"FAIL  {path}: cannot read as JSON ({type(error).__name__})", file=sys.stderr)
        return None
    return sheet, validate_selection(raw, sheet)


def _print_results(results: Sequence[CheckResult]) -> None:
    labels = {Status.PASSED: "ok   ", Status.FAILED: "FAIL ", Status.SKIPPED: "skip "}
    for check in results:
        print(f"{labels[check.status]} check {check.check}: {check.name}")
        for issue in check.issues:
            print(f"        {issue}")


if __name__ == "__main__":
    sys.exit(main())
