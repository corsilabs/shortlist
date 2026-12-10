"""Reading rendered files back: the text a parser would see, and how close it is to intended.

The file checks never trust the renderer. They open the PDF and the DOCX the
way an applicant tracking system would and judge what is actually in them.
"""

import io
import re
import zipfile
from dataclasses import dataclass
from difflib import SequenceMatcher

from docx import Document
from docx.document import Document as DocxDocument
from pypdf import PdfReader
from pypdf.errors import PyPdfError

BULLET_GLYPHS = "\u2022\u25e6\u2023"
_LINE_END_HYPHEN = re.compile(r"-[ \t]*\n[ \t]*")


class UnreadableFileError(Exception):
    """A rendered file could not be opened at all."""


@dataclass(frozen=True)
class RenderedFiles:
    pdf: bytes
    docx: bytes


def read_pdf(data: bytes) -> PdfReader:
    try:
        reader = PdfReader(io.BytesIO(data))
        len(reader.pages)  # forces the page tree to be read
    except (PyPdfError, ValueError, KeyError, OSError) as error:
        raise UnreadableFileError("pdf") from error
    return reader


def read_docx(data: bytes) -> DocxDocument:
    try:
        return Document(io.BytesIO(data))
    except (zipfile.BadZipFile, KeyError, ValueError, OSError) as error:
        raise UnreadableFileError("docx") from error


def pdf_text(reader: PdfReader) -> str:
    return "\n".join(page.extract_text() for page in reader.pages)


def docx_text(document: DocxDocument) -> str:
    """Body paragraphs only. Text in a table, text box or header is not resume text."""
    return "\n".join(paragraph.text for paragraph in document.paragraphs)


def tokens(text: str) -> list[str]:
    """Words in reading order, ignoring line wrapping and bullet glyphs.

    A PDF breaks ``support-ticket`` across lines after the hyphen; that is the
    same word, so a hyphen at a line end is joined to what follows.
    """
    joined = _LINE_END_HYPHEN.sub("-", text)
    for glyph in BULLET_GLYPHS:
        joined = joined.replace(glyph, " ")
    return joined.split()


def similarity(expected: str, actual: str) -> float:
    """Token-level similarity from 0 to 1 between intended and extracted text.

    ``2 * matching tokens / total tokens`` over the longest matching runs
    (difflib's ratio). Word order matters; whitespace and line breaks do not.
    """
    return SequenceMatcher(None, tokens(expected), tokens(actual), autojunk=False).ratio()
