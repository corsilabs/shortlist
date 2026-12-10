"""PDF renderer: the layout compiled through ``templates/resume.typ`` with Typst.

Byte-stable by construction: the font is the one bundled in the Typst
compiler (system fonts are ignored), the creation timestamp is fixed, and the
template receives canonical JSON.
"""

from pathlib import Path

import typst

from shortlist.errors import RenderError
from shortlist.rendering.canonical import canonical_json
from shortlist.rendering.layout import lay_out
from shortlist.rendering.render_input import RenderInput

# Like the schemas, the template lives at the repo root; bundling for Lambda (M3) changes
# this lookup and nothing else.
TEMPLATE = Path(__file__).resolve().parents[3] / "templates" / "resume.typ"

# 2000-01-01T00:00:00Z. Any fixed instant works; it must never be "now".
FIXED_TIMESTAMP = 946_684_800


def render_pdf(resume: RenderInput) -> bytes:
    """Render ``resume`` as a tagged, text-based PDF."""
    layout = canonical_json(lay_out(resume)).decode("utf-8")
    try:
        pdf = typst.compile(
            TEMPLATE,
            format="pdf",
            sys_inputs={"layout": layout},
            ignore_system_fonts=True,
            timestamp=FIXED_TIMESTAMP,
            pdf_tags=True,
        )
    except typst.TypstError as error:
        # The diagnostic can quote resume text, so it is not included.
        raise RenderError(f"Typst could not compile {TEMPLATE.name}: {error.message}") from error
    if not isinstance(pdf, bytes):
        raise RenderError("Typst returned no single PDF document")
    return pdf
