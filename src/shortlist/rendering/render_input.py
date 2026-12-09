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


class RenderRole(FrozenModel):
    title: str
    employer: str
    bullets: tuple[str, ...]
    location: str | None = None
    dates: str | None = None


class RenderProject(FrozenModel):
    name: str
    bullets: tuple[str, ...]
    dates: str | None = None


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
