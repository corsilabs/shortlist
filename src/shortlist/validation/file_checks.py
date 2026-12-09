"""Hard checks 7 to 12: the checks that need the rendered files.

Checks 8 to 11 open the PDF and DOCX and judge what is in them; 7 compares
with resumes approved before; 12 renders again. Order and numbering follow
docs/architecture.md section 6.
"""

import io
import zipfile
from collections.abc import Iterator, Mapping, Sequence

from docx.document import Document as DocxDocument
from pypdf import PdfReader

from shortlist.errors import Issue
from shortlist.rendering import RenderInput, lay_out, plain_text
from shortlist.validation.documents import (
    RenderedFiles,
    UnreadableFileError,
    docx_text,
    pdf_text,
    read_docx,
    read_pdf,
    similarity,
)
from shortlist.validation.hidden_text import docx_hidden_text, pdf_hidden_text, zero_width_issues
from shortlist.validation.history_check import check_history
from shortlist.validation.layout_lint import lint_docx, lint_pdf
from shortlist.validation.results import CheckResult, result, skipped
from shortlist.validation.stability import RENDERERS, Renderer, check_stability

DEFAULT_MAX_PAGES = 1
MIN_SIMILARITY = 0.98
OPENING_CHARACTERS = 300
_ARTIFACTS = ("\ufffd", "(cid:")


def validate_files(
    files: RenderedFiles,
    resume: RenderInput,
    *,
    approved: Sequence[RenderInput] = (),
    max_pages: int = DEFAULT_MAX_PAGES,
    renderers: Mapping[str, Renderer] = RENDERERS,
) -> tuple[CheckResult, ...]:
    """Run hard checks 7 to 12 on the files rendered from ``resume``.

    ``approved`` holds the render inputs of resumes the owner approved before.
    """
    history, stability = check_history(resume, approved), check_stability(resume, renderers)
    try:
        pdf, word = read_pdf(files.pdf), read_docx(files.docx)
    except UnreadableFileError as error:
        unreadable = Issue("unreadable-file", str(error), "the file could not be opened")
        return (history, skipped(8), result(9, [unreadable]), skipped(10), skipped(11), stability)

    expected = plain_text(lay_out(resume))
    extracted = {"pdf": pdf_text(pdf), "docx": docx_text(word)}
    with zipfile.ZipFile(io.BytesIO(files.docx)) as package:
        docx_parts = frozenset(package.namelist())

    return (
        history,
        result(8, _page_count(pdf, max_pages)),
        result(9, _text_extraction(expected, extracted, resume)),
        result(10, [*lint_pdf(pdf), *lint_docx(word, docx_parts)]),
        result(11, _hidden_text(pdf, word, {"expected": expected, **extracted})),
        stability,
    )


def _page_count(pdf: PdfReader, max_pages: int) -> Iterator[Issue]:
    """Check 8. Measured on the PDF: a DOCX has no page count until a word processor lays it out."""
    pages = len(pdf.pages)
    if pages > max_pages:
        yield Issue("too-many-pages", "pdf", f"{pages} pages, at most {max_pages} allowed")


def _text_extraction(
    expected: str, extracted: Mapping[str, str], resume: RenderInput
) -> Iterator[Issue]:
    """Check 9: each file reads back as the intended text, cleanly, with contact details first."""
    for name, text in extracted.items():
        score = similarity(expected, text)
        if score < MIN_SIMILARITY:
            yield Issue(
                "text-mismatch",
                name,
                f"extracted text is {score:.3f} similar to the expected text; "
                f"at least {MIN_SIMILARITY} needed",
            )
        for artifact in _ARTIFACTS:
            if artifact in text:
                label = "U+FFFD" if artifact == "\ufffd" else artifact
                yield Issue("extraction-artifact", name, f"extracted text contains {label}")
        opening = text[:OPENING_CHARACTERS]
        if resume.basics.name not in opening or resume.basics.email not in opening:
            yield Issue(
                "contact-not-at-top",
                name,
                f"name and email are not both in the first {OPENING_CHARACTERS} characters",
            )


def _hidden_text(pdf: PdfReader, word: DocxDocument, texts: dict[str, str]) -> Iterator[Issue]:
    """Check 11."""
    yield from zero_width_issues(texts)
    yield from pdf_hidden_text(pdf)
    yield from docx_hidden_text(word)
