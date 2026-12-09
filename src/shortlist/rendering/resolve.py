"""Resolve a selection against the fact sheet.

This is where "models never write facts" is carried out: every employer,
title, location, date, credential and contact detail in the result is copied
from the fact sheet by ID. The only model-written text that passes through is
the summary and the optional bullet rephrases, both of which the hard checks
have already constrained.
"""

from collections.abc import Sequence

from shortlist.fact_sheet import FactSheetIndex
from shortlist.fact_sheet.models import Role
from shortlist.rendering.render_input import (
    RenderBasics,
    RenderCertification,
    RenderEducation,
    RenderInput,
    RenderProject,
    RenderRole,
    RenderSkillGroup,
)
from shortlist.selection import Bullet, Selection

# Fixed English abbreviations: output must not depend on the machine's locale.
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_PRESENT = "present"


def format_month(year_month: str) -> str:
    """``2022-03`` becomes ``Mar 2022``."""
    year, month = year_month.split("-")
    return f"{_MONTHS[int(month) - 1]} {year}"


def format_span(start: str | None, end: str | None) -> str | None:
    """``("2022-03", "present")`` becomes ``Mar 2022 - Present``."""
    if start is None:
        return None
    if end is None:
        return format_month(start)
    return f"{format_month(start)} - {'Present' if end == _PRESENT else format_month(end)}"


def resolve(selection: Selection, index: FactSheetIndex) -> RenderInput:
    """Build the render input for ``selection``.

    Call only after hard check 1 has passed: an ID that is not in the fact
    sheet raises ``KeyError``.
    """
    sheet = index.sheet
    headline = index.headlines[selection.headline_id].text if selection.headline_id else None

    selected_roles = sorted(
        ((index.roles[chosen.role_id], chosen.bullets) for chosen in selection.roles),
        key=lambda pair: _recency(pair[0]),
        reverse=True,
    )

    return RenderInput(
        basics=RenderBasics(
            name=sheet.basics.name,
            headline=headline,
            email=sheet.basics.email,
            phone=sheet.basics.phone,
            location=sheet.basics.location,
            links=sheet.basics.links,
        ),
        summary=tuple(sentence.text for sentence in selection.summary),
        roles=tuple(
            RenderRole(
                title=role.title,
                employer=role.employer,
                location=role.location,
                dates=format_span(role.start, role.end),
                bullets=_bullet_texts(bullets, index),
            )
            for role, bullets in selected_roles
        ),
        projects=tuple(
            RenderProject(
                name=index.projects[chosen.project_id].name,
                dates=format_span(
                    index.projects[chosen.project_id].start, index.projects[chosen.project_id].end
                ),
                bullets=_bullet_texts(chosen.bullets, index),
            )
            for chosen in selection.projects
        ),
        skills=_skill_groups(selection, index),
        education=tuple(
            RenderEducation(
                credential=index.education[entry_id].credential,
                institution=index.education[entry_id].institution,
                end=_optional_month(index.education[entry_id].end),
            )
            for entry_id in selection.education_ids
        ),
        certifications=tuple(
            RenderCertification(
                name=index.certifications[cert_id].name,
                issuer=index.certifications[cert_id].issuer,
                issued=_optional_month(index.certifications[cert_id].issued),
            )
            for cert_id in selection.certification_ids
        ),
    )


def _recency(role: Role) -> tuple[str, str]:
    """Sort key: current roles first, then by end date, then by start date."""
    end = role.end or role.start
    return ("9999-12" if end == _PRESENT else end, role.start)


def _optional_month(year_month: str | None) -> str | None:
    return format_month(year_month) if year_month else None


def _bullet_texts(bullets: Sequence[Bullet], index: FactSheetIndex) -> tuple[str, ...]:
    return tuple(bullet.rephrase or index.facts[bullet.fact_id].text for bullet in bullets)


def _skill_groups(selection: Selection, index: FactSheetIndex) -> tuple[RenderSkillGroup, ...]:
    """Group skills by category, keeping the model's order within and across groups."""
    groups: dict[str, list[str]] = {}
    for chosen in selection.skills:
        skill = index.skills[chosen.skill_id]
        groups.setdefault(skill.category, []).append(chosen.display_as or skill.name)
    return tuple(
        RenderSkillGroup(category=category, items=tuple(items))
        for category, items in groups.items()
    )
