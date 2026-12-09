"""Turning a validated selection into the input both renderers read."""

from shortlist.rendering.render_input import (
    RenderBasics,
    RenderCertification,
    RenderEducation,
    RenderInput,
    RenderProject,
    RenderRole,
    RenderSkillGroup,
)
from shortlist.rendering.resolve import format_month, format_span, resolve

__all__ = [
    "RenderBasics",
    "RenderCertification",
    "RenderEducation",
    "RenderInput",
    "RenderProject",
    "RenderRole",
    "RenderSkillGroup",
    "format_month",
    "format_span",
    "resolve",
]
