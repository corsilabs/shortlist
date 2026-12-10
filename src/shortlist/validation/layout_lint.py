"""Hard check 10: nothing in either file that makes a parser misread it.

No tables, text boxes, images, or header and footer content; fonts embedded
and the PDF tagged. Sources for each rule: docs/resume-format.md.
"""

from collections.abc import Iterator
from typing import Any

from docx.document import Document as DocxDocument
from pypdf import PdfReader
from pypdf.generic import ContentStream, DictionaryObject

from shortlist.errors import Issue

_FONT_FILE_KEYS = ("/FontFile", "/FontFile2", "/FontFile3")
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_TABLE = f"{_W}tbl"
_IMAGE = f"{_W}drawing"
_TEXT_BOXES = (
    f"{_W}txbxContent",
    f"{_W}pict",
    "{http://schemas.openxmlformats.org/markup-compatibility/2006}AlternateContent",
)


def lint_pdf(reader: PdfReader) -> Iterator[Issue]:
    catalog = _resolved(reader.trailer["/Root"])
    marked = _resolved(catalog.get("/MarkInfo"))
    if "/StructTreeRoot" not in catalog or not (marked and marked.get("/Marked")):
        yield Issue("untagged", "pdf", "the PDF has no structure tags")
    else:
        kinds = set(_structure_types(catalog["/StructTreeRoot"]))
        if "/Table" in kinds:
            yield Issue("table", "pdf", "the PDF contains a table")
        if "/Figure" in kinds:
            yield Issue("image", "pdf", "the PDF contains a figure")

    for number, page in enumerate(reader.pages, start=1):
        path = f"pdf/page/{number}"
        if any(True for _ in page.images):
            yield Issue("image", path, "the page contains an image")
        for name, font in _fonts(page):
            if not _is_embedded(font):
                yield Issue("font-not-embedded", path, f"font {name} is not embedded")
        if _has_pagination_artifact(page, reader):
            yield Issue("header-footer", path, "the page has header or footer content")


def lint_docx(document: DocxDocument, part_names: frozenset[str]) -> Iterator[Issue]:
    body = document.element.body
    if _contains(body, _TABLE):
        yield Issue("table", "docx", "the DOCX contains a table")
    if _contains(body, *_TEXT_BOXES):
        yield Issue("text-box", "docx", "the DOCX contains a text box or drawing shape")
    has_media = any(name.startswith("word/media/") for name in part_names)
    if has_media or _contains(body, _IMAGE):
        yield Issue("image", "docx", "the DOCX contains an image")
    if _has_header_or_footer_text(document):
        yield Issue("header-footer", "docx", "the DOCX has header or footer content")


def _contains(element: Any, *tags: str) -> bool:
    return next(element.iter(*tags), None) is not None


def _resolved(value: Any) -> Any:
    return value.get_object() if hasattr(value, "get_object") else value


def _structure_types(node: Any) -> Iterator[str]:
    """Every structure type (``/P``, ``/Table``, ...) in a tagged PDF's structure tree."""
    pending = [node]
    seen: set[int] = set()
    while pending:
        current = _resolved(pending.pop())
        if not isinstance(current, DictionaryObject) or id(current) in seen:
            continue
        seen.add(id(current))
        if "/S" in current:
            yield str(current["/S"])
        children = _resolved(current.get("/K"))
        if isinstance(children, list):
            pending.extend(children)
        elif children is not None:
            pending.append(children)


def _fonts(page: Any) -> Iterator[tuple[str, DictionaryObject]]:
    resources = _resolved(page.get("/Resources")) or {}
    fonts = _resolved(resources.get("/Font")) or {}
    for name, font in fonts.items():
        yield str(name), _resolved(font)


def _is_embedded(font: DictionaryObject) -> bool:
    descendants = _resolved(font.get("/DescendantFonts"))
    target = _resolved(descendants[0]) if descendants else font
    descriptor = _resolved(target.get("/FontDescriptor"))
    return descriptor is not None and any(key in descriptor for key in _FONT_FILE_KEYS)


def _has_pagination_artifact(page: Any, reader: PdfReader) -> bool:
    """A tagged PDF marks header and footer content as a pagination artifact."""
    contents = page.get_contents()
    if contents is None:
        return False
    for operands, operator in ContentStream(contents, reader).operations:
        if operator != b"BDC" or len(operands) < 2 or str(operands[0]) != "/Artifact":
            continue
        properties = _resolved(operands[1])
        if isinstance(properties, DictionaryObject) and properties.get("/Type") == "/Pagination":
            return True
    return False


def _has_header_or_footer_text(document: DocxDocument) -> bool:
    for section in document.sections:
        for area in (
            section.header,
            section.footer,
            section.first_page_header,
            section.first_page_footer,
            section.even_page_header,
            section.even_page_footer,
        ):
            if area.is_linked_to_previous:
                continue  # no content of its own
            if area.tables or any(paragraph.text.strip() for paragraph in area.paragraphs):
                return True
    return False
