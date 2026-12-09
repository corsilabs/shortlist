"""Resolve a selection against the fact sheet.

This is where "models never write facts" is carried out: every employer,
title, location, date, credential and contact detail in the result is copied
from the fact sheet by ID. The only model-written text that passes through is
the summary and the optional bullet rephrases, both of which the hard checks
have already constrained.
"""

from collections.abc import Sequence

from shortlist.fact_sheet import FactSheetIndex
from shortlist.fact_sheet.index import PRESENT, recency
from shortlist.fact_sheet.models import Role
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
from shortlist.selection import Bullet, Selection

# Fixed English abbreviations: output must not depend on the machine's locale.
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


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
    return f"{format_month(start)} - {'Present' if end == PRESENT else format_month(end)}"


def resolve(selection: Selection, index: FactSheetIndex) -> RenderInput:
    """Build the render input for ``selection``.

    Call only after hard check 1 has passed: an ID that is not in the fact
    sheet raises ``KeyError``.
    """
    sheet = index.sheet
    headline = index.headlines[selection.headline_id].text if selection.headline_id else None

    # One block per employer, newest first, whatever order the model listed them in.
    selected_employers = sorted(
        (
            (index.employer_roles[index.roles[chosen.role_id].employer], chosen.bullets)
            for chosen in selection.roles
        ),
        key=lambda pair: recency(pair[0][0]),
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
            _employer_block(roles, _bullet_texts(bullets, index))
            for roles, bullets in selected_employers
        ),
        projects=tuple(
            RenderProject(
                name=index.projects[chosen.project_id].name,
                url=index.projects[chosen.project_id].url,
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
        interests=_interests(selection, index),
        leadership=tuple(index.leadership[entry_id].text for entry_id in selection.leadership_ids),
    )


def _interests(selection: Selection, index: FactSheetIndex) -> tuple[str, ...]:
    """The chosen interests in the selection's order, with must-include ones moved to the end.

    The owner wants a marked interest to close the line (D30). Code places it, so the
    position does not depend on the model.
    """
    chosen = [index.interests[interest_id] for interest_id in selection.interest_ids]
    ordered = sorted(chosen, key=lambda interest: interest.must_include)  # stable
    return tuple(interest.text for interest in ordered)


def _employer_block(roles: Sequence[Role], bullets: tuple[str, ...]) -> RenderRole:
    """Every title held at one employer, each with its own dates, over one bullet list.

    All of the employer's roles are listed, not only those a bullet came from:
    leaving one out would make the others appear to cover its years.
    """
    locations = {role.location for role in roles}
    shared_location = locations.pop() if len(locations) == 1 else None
    return RenderRole(
        employer=roles[0].employer,
        location=shared_location,
        positions=tuple(
            RenderPosition(
                title=role.title,
                dates=format_span(role.start, role.end),
                location=None if shared_location else role.location,
            )
            for role in roles
        ),
        bullets=bullets,
    )


def _optional_month(year_month: str | None) -> str | None:
    return format_month(year_month) if year_month else None


def _bullet_texts(bullets: Sequence[Bullet], index: FactSheetIndex) -> tuple[str, ...]:
    return tuple(bullet.rephrase or index.facts[bullet.fact_id].text for bullet in bullets)


def _skill_groups(selection: Selection, index: FactSheetIndex) -> tuple[RenderSkillGroup, ...]:
    """Group skills by category, keeping the model's order within and across categories.

    Within a category, two or more chosen skills that share a ``group`` print as
    one item, "AWS (Lambda, S3)", where the first of them was chosen. A group with
    a single chosen skill prints that skill's plain name: "AWS (Lambda)" would say
    less in more space. The group name and labels come from the fact sheet.
    """
    chosen = [(index.skills[pick.skill_id], pick.display_as) for pick in selection.skills]
    members: dict[tuple[str, str], list[str]] = {}
    for skill, _ in chosen:
        if skill.group:
            members.setdefault((skill.category, skill.group), []).append(
                skill.group_label or skill.name
            )

    categories: dict[str, list[str]] = {}
    printed: set[tuple[str, str]] = set()
    for skill, display_as in chosen:
        items = categories.setdefault(skill.category, [])
        key = (skill.category, skill.group or "")
        labels = members.get(key, [])
        if len(labels) < 2:
            items.append(display_as or skill.name)
        elif key not in printed:
            printed.add(key)
            items.append(f"{skill.group} ({', '.join(labels)})")
    return tuple(
        RenderSkillGroup(category=category, items=tuple(items))
        for category, items in categories.items()
    )
