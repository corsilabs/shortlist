"""DOCX renderer: the layout written with python-docx from named styles.

Byte-stable by construction: document properties are fixed, and the package
is rewritten with fixed zip timestamps and attributes. The file holds only
body paragraphs: no tables, text boxes, images, headers or footers.
"""

import io
import zipfile
from datetime import UTC, datetime

from docx import Document
from docx.document import Document as DocxDocument
from docx.enum.style import WD_STYLE_TYPE
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.styles.style import ParagraphStyle

from shortlist.rendering.layout import CONTACT_SEPARATOR, Block, Kind, lay_out
from shortlist.rendering.render_input import RenderInput

# A font every copy of Word has. A DOCX names its font rather than embedding it.
FONT = "Arial"
BLACK = RGBColor(0, 0, 0)

FIXED_DATE = datetime(2000, 1, 1, tzinfo=UTC)
ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)  # the earliest date a zip entry can carry

ENTRY_STYLE = "Resume Entry"
_STYLE_FOR = {
    Kind.NAME: "Title",
    Kind.HEADLINE: "Normal",
    Kind.CONTACT: "Normal",
    Kind.SECTION: "Heading 1",
    Kind.ENTRY: ENTRY_STYLE,
    Kind.POSITION: "Normal",
    Kind.DETAIL: "Normal",
    Kind.BULLET: "List Bullet",
    Kind.LABELLED: "Normal",
}


def render_docx(resume: RenderInput) -> bytes:
    """Render ``resume`` as a single-column DOCX."""
    layout = lay_out(resume)
    document = Document()
    _drop_thumbnail(document)
    _set_properties(document, title=layout.title, author=layout.author)
    _set_page(document)
    _define_styles(document)
    for block in layout.blocks:
        _add_block(document, block)

    saved = io.BytesIO()
    document.save(saved)
    return _with_fixed_zip_metadata(saved.getvalue())


def _add_block(document: DocxDocument, block: Block) -> None:
    paragraph = document.add_paragraph(style=_STYLE_FOR[block.kind])
    if block.kind is Kind.LABELLED:
        paragraph.add_run(f"{block.label}:").bold = True
        paragraph.add_run(f" {block.text}")
    elif block.kind is Kind.POSITION:
        paragraph.add_run(block.label or "").italic = True
        if block.text:
            paragraph.add_run(f", {block.text}")
    elif block.kind is Kind.CONTACT:
        paragraph.add_run(CONTACT_SEPARATOR.join(block.parts))
    else:
        paragraph.add_run(block.text)


def _set_properties(document: DocxDocument, *, title: str, author: str) -> None:
    properties = document.core_properties
    properties.title = title
    properties.author = author
    properties.last_modified_by = author
    properties.created = FIXED_DATE
    properties.modified = FIXED_DATE
    properties.revision = 1
    # The default template fills these in; a resume must carry no hidden text.
    properties.comments = ""
    properties.keywords = ""
    properties.subject = ""
    properties.category = ""


def _set_page(document: DocxDocument) -> None:
    for section in document.sections:
        section.page_width, section.page_height = Inches(8.5), Inches(11)
        section.left_margin = section.right_margin = Inches(0.75)
        section.top_margin = section.bottom_margin = Inches(0.7)


def _define_styles(document: DocxDocument) -> None:
    styles = document.styles

    normal = _paragraph_style(document, "Normal")
    _set_font(normal, size=10)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(1)
    normal.paragraph_format.line_spacing = 1.0

    name = _paragraph_style(document, "Title")
    _set_font(name, size=18, bold=True)
    name.paragraph_format.space_after = Pt(2)
    _set_bottom_border(name, visible=False)

    section = _paragraph_style(document, "Heading 1")
    _set_font(section, size=11, bold=True)
    section.paragraph_format.space_before = Pt(10)
    section.paragraph_format.space_after = Pt(4)
    _set_bottom_border(section, visible=True)

    entry = styles.add_style(ENTRY_STYLE, WD_STYLE_TYPE.PARAGRAPH)
    entry.base_style = normal
    entry.font.bold = True
    entry.paragraph_format.space_before = Pt(6)
    entry.paragraph_format.keep_with_next = True

    bullet = _paragraph_style(document, "List Bullet")
    bullet.paragraph_format.space_after = Pt(1)


def _paragraph_style(document: DocxDocument, name: str) -> ParagraphStyle:
    style = document.styles[name]
    if not isinstance(style, ParagraphStyle):
        raise TypeError(f"{name!r} is not a paragraph style in the base template")
    return style


def _set_font(style: ParagraphStyle, *, size: int, bold: bool = False) -> None:
    style.font.name = FONT
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.color.rgb = BLACK
    # The template's heading styles point at theme fonts, which win over a named font.
    fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for attribute in list(fonts.attrib):
        del fonts.attrib[attribute]
    for script in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(script), FONT)


def _set_bottom_border(style: ParagraphStyle, *, visible: bool) -> None:
    """Draw or remove the rule under a paragraph style. A border is not a table or shape."""
    properties = style.element.get_or_add_pPr()
    for existing in properties.findall(qn("w:pBdr")):
        properties.remove(existing)
    if not visible:
        return
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    for attribute, value in (("val", "single"), ("sz", "4"), ("space", "1"), ("color", "000000")):
        bottom.set(qn(f"w:{attribute}"), value)
    borders.append(bottom)
    properties.insert_element_before(
        borders,
        "w:shd",
        "w:tabs",
        "w:suppressAutoHyphens",
        "w:spacing",
        "w:ind",
        "w:jc",
        "w:outlineLvl",
    )


def _drop_thumbnail(document: DocxDocument) -> None:
    """Remove the preview image that python-docx's base template carries."""
    relationships = document.part.package.rels
    for key in [
        key for key, rel in relationships.items() if rel.reltype == RELATIONSHIP_TYPE.THUMBNAIL
    ]:
        del relationships[key]


def _with_fixed_zip_metadata(package: bytes) -> bytes:
    """Rewrite a zip so that no entry records when or where it was made."""
    out = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(package)) as source,
        zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as target,
    ):
        for entry in source.infolist():
            info = zipfile.ZipInfo(entry.filename, date_time=ZIP_EPOCH)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0
            info.external_attr = 0
            target.writestr(info, source.read(entry.filename), compresslevel=9)
    return out.getvalue()
