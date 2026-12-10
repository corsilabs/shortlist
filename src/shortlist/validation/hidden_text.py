"""Hard check 11: no text a parser can read that a person cannot see.

Hidden keywords are the classic way to game a resume screen, and screens
detect and penalise them. This project never writes them (AGENTS.md rule 2);
this check proves it for every file, whatever produced the text.

Covered: white or near-white text, text too small to read, text in an
invisible mode, zero-width characters, and keyword lists in document
properties. Not covered: text hidden behind a shape, placed off the page, or
drawn inside a PDF form object; check 10 forbids the shapes and images that
would need, and the renderers produce none.
"""

from collections.abc import Iterator, Mapping
from typing import Any

from docx.document import Document as DocxDocument
from docx.oxml.ns import qn
from pypdf import PdfReader
from pypdf.generic import ContentStream

from shortlist.errors import Issue

MIN_FONT_SIZE_PT = 5.0
MAX_LUMINANCE = 0.75
"""Text lighter than this on a white page is treated as hidden (black is 0, white is 1)."""

# Soft hyphen, zero-width spaces and joiners, direction marks and overrides, invisible operators.
ZERO_WIDTH = frozenset(
    "\u00ad\u180e\u200b\u200c\u200d\u200e\u200f\u202a\u202b\u202c\u202d\u202e"
    "\u2060\u2061\u2062\u2063\u2064\ufeff"
)

_INVISIBLE_RENDER_MODE = 3
_SHOW_TEXT = frozenset({b"Tj", b"TJ", b"'", b'"'})
_FILL_COLOUR = frozenset({b"g", b"rg", b"k", b"sc", b"scn"})
_LIGHT_THEME_COLOURS = frozenset({"background1", "background2", "light1", "light2"})


def zero_width_issues(texts: dict[str, str]) -> Iterator[Issue]:
    for path, text in texts.items():
        count = sum(1 for character in text if character in ZERO_WIDTH)
        if count:
            yield Issue("zero-width-character", path, f"{count} zero-width character(s)")


# --- PDF --------------------------------------------------------------------------------------


def pdf_hidden_text(reader: PdfReader) -> Iterator[Issue]:
    metadata: Mapping[str, Any] = reader.metadata or {}
    for key in ("/Keywords", "/Subject"):
        if str(metadata.get(key) or "").strip():
            yield Issue("metadata-keywords", "pdf", f"document property {key[1:]} is filled in")

    for number, page in enumerate(reader.pages, start=1):
        contents = page.get_contents()
        if contents is None:
            continue
        for code in sorted(_pdf_page_findings(ContentStream(contents, reader).operations)):
            yield Issue(code, f"pdf/page/{number}", _MESSAGES[code])


_MESSAGES = {
    "light-text": "text is white or nearly white",
    "tiny-text": f"text is smaller than {MIN_FONT_SIZE_PT:g} pt",
    "invisible-text": "text is drawn in an invisible mode",
}


def _pdf_page_findings(operations: list[tuple[Any, bytes]]) -> set[str]:
    """Walk a page's drawing operators, tracking the state each piece of text is drawn in."""
    findings: set[str] = set()
    state = {"luminance": 0.0, "size": 12.0, "scale": 1.0, "mode": 0}
    saved: list[dict[str, float]] = []
    for operands, operator in operations:
        if operator == b"q":
            saved.append(dict(state))
        elif operator == b"Q" and saved:
            state = saved.pop()
        elif operator == b"BT":
            state["scale"] = 1.0
        elif operator in _FILL_COLOUR:
            luminance = _luminance([_number(value) for value in operands])
            if luminance is not None:
                state["luminance"] = luminance
        elif operator == b"Tf" and len(operands) == 2:
            state["size"] = _number(operands[1]) or 0.0
        elif operator == b"Tm" and len(operands) == 6:
            state["scale"] = abs(_number(operands[3]) or 0.0)
        elif operator == b"Tr" and operands:
            state["mode"] = _number(operands[0]) or 0
        elif operator in _SHOW_TEXT:
            if state["mode"] == _INVISIBLE_RENDER_MODE:
                findings.add("invisible-text")
            if state["luminance"] > MAX_LUMINANCE:
                findings.add("light-text")
            if state["size"] * state["scale"] < MIN_FONT_SIZE_PT:
                findings.add("tiny-text")
    return findings


def _number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _luminance(components: list[float | None]) -> float | None:
    """Relative luminance of a grey, RGB or CMYK colour; ``None`` for a pattern or unknown."""
    if any(component is None for component in components):
        return None
    values = [component for component in components if component is not None]
    if len(values) == 1:
        return values[0]
    if len(values) == 3:
        red, green, blue = values
        return 0.2126 * red + 0.7152 * green + 0.0722 * blue
    if len(values) == 4:
        cyan, magenta, yellow, black = values
        return _luminance(
            [(1 - cyan) * (1 - black), (1 - magenta) * (1 - black), (1 - yellow) * (1 - black)]
        )
    return None


# --- DOCX -------------------------------------------------------------------------------------


def docx_hidden_text(document: DocxDocument) -> Iterator[Issue]:
    properties = document.core_properties
    for field in ("keywords", "subject", "comments", "category"):
        if (getattr(properties, field) or "").strip():
            yield Issue("metadata-keywords", "docx", f"document property {field} is filled in")

    styles = _StyleFormatting(document)
    findings: set[str] = set()
    for paragraph in document.element.body.iter(qn("w:p")):
        paragraph_style = _style_id(paragraph.find(qn("w:pPr")), "w:pStyle")
        for run in paragraph.iter(qn("w:r")):
            if not "".join(text.text or "" for text in run.iter(qn("w:t"))).strip():
                continue
            run_properties = run.find(qn("w:rPr"))
            formatting = styles.resolve(
                run_properties, _style_id(run_properties, "w:rStyle"), paragraph_style
            )
            if formatting.get("hidden"):
                findings.add("invisible-text")
            if formatting.get("light"):
                findings.add("light-text")
            size = formatting.get("size")
            if isinstance(size, float) and size < MIN_FONT_SIZE_PT:
                findings.add("tiny-text")
    for code in sorted(findings):
        yield Issue(code, "docx", _MESSAGES[code])


def _style_id(properties: Any, tag: str) -> str | None:
    if properties is None:
        return None
    element = properties.find(qn(tag))
    return None if element is None else element.get(qn("w:val"))


def _direct_formatting(properties: Any) -> dict[str, bool | float]:
    """The colour, size and visibility a ``w:rPr`` element sets itself."""
    found: dict[str, bool | float] = {}
    if properties is None:
        return found
    for tag in ("w:vanish", "w:webHidden"):
        element = properties.find(qn(tag))
        if element is not None:
            found["hidden"] = element.get(qn("w:val")) not in ("0", "false")
    colour = properties.find(qn("w:color"))
    if colour is not None:
        found["light"] = _is_light(colour.get(qn("w:val")), colour.get(qn("w:themeColor")))
    size = properties.find(qn("w:sz"))
    if size is not None:
        half_points = _number(size.get(qn("w:val")))
        if half_points is not None:
            found["size"] = half_points / 2
    return found


def _is_light(hex_colour: str | None, theme_colour: str | None) -> bool:
    if theme_colour in _LIGHT_THEME_COLOURS:
        return True
    if not hex_colour or len(hex_colour) != 6:
        return False  # "auto" is the reader's default text colour
    try:
        red, green, blue = (int(hex_colour[i : i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return False
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue > MAX_LUMINANCE


class _StyleFormatting:
    """Resolves what a run looks like after its styles are applied.

    Word applies, weakest first: the paragraph style and what it is based on,
    the character style and what it is based on, then the run's own settings.
    """

    def __init__(self, document: DocxDocument) -> None:
        self._styles: dict[str, tuple[str | None, dict[str, bool | float]]] = {}
        self._default_paragraph_style: str | None = None
        for style in document.styles.element.iter(qn("w:style")):
            style_id = style.get(qn("w:styleId"))
            if style_id is None:
                continue
            based_on = style.find(qn("w:basedOn"))
            self._styles[style_id] = (
                None if based_on is None else based_on.get(qn("w:val")),
                _direct_formatting(style.find(qn("w:rPr"))),
            )
            if style.get(qn("w:type")) == "paragraph" and style.get(qn("w:default")) == "1":
                self._default_paragraph_style = style_id

    def _chain(self, style_id: str | None) -> dict[str, bool | float]:
        layers: list[dict[str, bool | float]] = []
        seen: set[str] = set()
        current = style_id
        while current is not None and current in self._styles and current not in seen:
            seen.add(current)
            based_on, formatting = self._styles[current]
            layers.append(formatting)
            current = based_on
        merged: dict[str, bool | float] = {}
        for layer in reversed(layers):
            merged.update(layer)
        return merged

    def resolve(
        self, run_properties: Any, run_style: str | None, paragraph_style: str | None
    ) -> dict[str, bool | float]:
        merged = self._chain(paragraph_style or self._default_paragraph_style)
        merged.update(self._chain(run_style))
        merged.update(_direct_formatting(run_properties))
        return merged
