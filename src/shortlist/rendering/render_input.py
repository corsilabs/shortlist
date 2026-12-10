"""The render input: everything a renderer prints, and nothing else.

Both the DOCX and PDF renderers read this shape, so the two files always carry
the same content. ``templates/resume.example.json`` is an instance of it.
"""

from shortlist._base import FrozenModel
from shortlist.fact_sheet.models import Link


class RenderBasics(FrozenModel):
    name: str
    email: str
    location: str
    headline: str | None = None
    phone: str | None = None
    links: tuple[Link, ...] = ()


class RenderPosition(FrozenModel):
    """One title held at an employer, with its own dates."""

    title: str
    dates: str | None = None
    location: str | None = None
    """Set only when the employer's positions were in different places."""


class RenderRole(FrozenModel):
    """One employer: every title held there, newest first, and one shared bullet list."""

    employer: str
    positions: tuple[RenderPosition, ...]
    bullets: tuple[str, ...]
    location: str | None = None
    """Set when every position was in the same place."""


class RenderProject(FrozenModel):
    name: str
    bullets: tuple[str, ...]
    url: str | None = None  # printed only when the project is published


class RenderSkillGroup(FrozenModel):
    category: str
    items: tuple[str, ...]


class RenderEducation(FrozenModel):
    credential: str
    institution: str
    end: str | None = None


class RenderCertification(FrozenModel):
    name: str
    issuer: str
    issued: str | None = None


class RenderInput(FrozenModel):
    basics: RenderBasics
    summary: tuple[str, ...]
    roles: tuple[RenderRole, ...]
    skills: tuple[RenderSkillGroup, ...]
    projects: tuple[RenderProject, ...] = ()
    education: tuple[RenderEducation, ...] = ()
    certifications: tuple[RenderCertification, ...] = ()
    interests: tuple[str, ...] = ()
    leadership: tuple[str, ...] = ()
