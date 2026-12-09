"""Run every hard check on one draft: the selection, then the files rendered from it.

This is the one place that decides the order (selection checks, resolve,
render, file checks), so the command line, the tailoring step and later the
validation Lambda all judge a draft the same way.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from shortlist.fact_sheet import FactSheet, FactSheetIndex
from shortlist.rendering import RenderInput, render_docx, render_pdf, resolve
from shortlist.selection import Selection
from shortlist.validation import (
    DEFAULT_MAX_PAGES,
    CheckResult,
    RenderedFiles,
    Status,
    validate_files,
    validate_selection,
)


@dataclass(frozen=True)
class Evaluation:
    selection: Selection | None
    """The parsed selection, or ``None`` if it did not match the schema."""
    results: tuple[CheckResult, ...]
    """Selection checks, followed by the file checks if the files were rendered."""
    resume: RenderInput | None = None
    files: RenderedFiles | None = None
    """Both ``None`` unless the selection passed its own checks: nothing else is rendered."""

    @property
    def passed(self) -> bool:
        return self.files is not None and not self.failures

    @property
    def failures(self) -> tuple[CheckResult, ...]:
        return tuple(check for check in self.results if check.status is Status.FAILED)


def evaluate(
    raw: object,
    sheet: FactSheet,
    *,
    approved: Sequence[RenderInput] = (),
    max_pages: int = DEFAULT_MAX_PAGES,
) -> Evaluation:
    """Check ``raw`` (a selection as parsed JSON) and the resume it produces.

    Raises ``RenderError`` if a renderer cannot produce a file from a selection
    that passed its checks.
    """
    report = validate_selection(raw, sheet)
    if report.selection is None or not report.passed:
        return Evaluation(report.selection, report.results)

    resume = resolve(report.selection, FactSheetIndex.build(sheet))
    files = RenderedFiles(pdf=render_pdf(resume), docx=render_docx(resume))
    file_results = validate_files(files, resume, approved=approved, max_pages=max_pages)
    return Evaluation(report.selection, (*report.results, *file_results), resume, files)
