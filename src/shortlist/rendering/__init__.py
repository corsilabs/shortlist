"""Turning a validated selection into DOCX and PDF files."""

from shortlist.rendering.canonical import canonical_json
from shortlist.rendering.layout import Block, Kind, Layout, lay_out, plain_text
from shortlist.rendering.pdf import render_pdf
from shortlist.rendering.render_input import (
    RenderBasics,
    RenderCertification,
    RenderEducation,
    RenderInput,
    RenderPosition,
    RenderProject,
    RenderRole,
    RenderSkillGroup,
)
from shortlist.rendering.resolve import format_month, format_span, resolve
from shortlist.rendering.word import render_docx

__all__ = [
    "Block",
    "Kind",
    "Layout",
    "RenderBasics",
    "RenderCertification",
    "RenderEducation",
    "RenderInput",
    "RenderPosition",
    "RenderProject",
    "RenderRole",
    "RenderSkillGroup",
    "canonical_json",
    "format_month",
    "format_span",
    "lay_out",
    "plain_text",
    "render_docx",
    "render_pdf",
    "resolve",
]
