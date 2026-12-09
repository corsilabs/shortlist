"""How full a page is, in lines, estimated from the layout without rendering.

The figures describe ``templates/resume.typ`` (US Letter, 10 pt, 0.5 in top
and bottom margins) and were measured by growing real resumes until the PDF
ran to a second page: drafts estimated at 62 lines or fewer fitted, and those
at 63 or more did not. The estimate guides the model and tells the owner how
much of the page a draft uses. Hard check 8 still counts the real pages.
"""

import math

from shortlist.rendering.layout import Kind, Layout

PAGE_LINES = 62
LINE_CHARACTERS = 118
BULLET_LINE_CHARACTERS = 114  # a bullet is indented
# Space above and below a block, in lines, on top of its own text.
EXTRA_LINES = {Kind.SECTION: 1.0, Kind.ENTRY: 0.5, Kind.NAME: 0.7}


def estimated_lines(layout: Layout) -> float:
    total = 0.0
    for block in layout.blocks:
        width = BULLET_LINE_CHARACTERS if block.kind is Kind.BULLET else LINE_CHARACTERS
        total += max(1, math.ceil(len(block.line) / width)) + EXTRA_LINES.get(block.kind, 0.0)
    return total
