"""Typed view of a resume selection: the only resume output a model may produce.

The field set mirrors ``schemas/resume_selection.schema.json``. A selection
holds IDs, an order, optional rephrases and a cited summary. It has no field
for an employer, title, date, credential, interest or contact detail, so a model cannot
write one; code copies those from the fact sheet by ID.
"""

from shortlist._base import FrozenModel, Slug


class Bullet(FrozenModel):
    fact_id: Slug
    rephrase: str | None = None


class SummarySentence(FrozenModel):
    text: str
    fact_ids: tuple[Slug, ...]


class RoleSelection(FrozenModel):
    role_id: Slug
    bullets: tuple[Bullet, ...]


class ProjectSelection(FrozenModel):
    project_id: Slug
    bullets: tuple[Bullet, ...]


class SkillSelection(FrozenModel):
    skill_id: Slug
    display_as: str | None = None


class Selection(FrozenModel):
    fact_sheet_version: str
    summary: tuple[SummarySentence, ...]
    roles: tuple[RoleSelection, ...]
    skills: tuple[SkillSelection, ...]
    headline_id: Slug | None = None
    projects: tuple[ProjectSelection, ...] = ()
    education_ids: tuple[Slug, ...] = ()
    certification_ids: tuple[Slug, ...] = ()
    interest_ids: tuple[Slug, ...] = ()
    leadership_ids: tuple[Slug, ...] = ()
    gaps: tuple[str, ...] = ()
