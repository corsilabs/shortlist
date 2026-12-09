"""Typed, immutable view of a fact sheet.

The field set mirrors ``schemas/fact_sheet.schema.json``. The schema is the
contract and is checked first; these models exist so the rest of the code works
with attributes and types instead of nested dictionaries. They are frozen
because identity fields are copied to the resume by code and must not change
after loading.
"""

from collections.abc import Iterator
from typing import Literal

from shortlist._base import FrozenModel as _Model
from shortlist._base import Slug, YearMonth

EndDate = YearMonth | Literal["present"]

EmploymentType = Literal["full_time", "part_time", "contract", "internship", "self_employed"]
SkillLevel = Literal["working", "proficient", "expert"]
Strength = Literal["core", "supporting"]


class Link(_Model):
    label: str
    url: str


class Headline(_Model):
    id: Slug
    text: str


class Basics(_Model):
    name: str
    email: str
    location: str
    phone: str | None = None
    links: tuple[Link, ...] = ()
    headlines: tuple[Headline, ...] = ()


class Fact(_Model):
    """One claim, true exactly as written in ``text``."""

    id: Slug
    text: str
    skills: tuple[Slug, ...]
    metrics: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    strength: Strength | None = None
    evidence: str | None = None
    must_include: bool = False


class Role(_Model):
    id: Slug
    employer: str
    title: str
    start: YearMonth
    facts: tuple[Fact, ...]
    location: str | None = None
    end: EndDate | None = None
    employment_type: EmploymentType | None = None
    context: str | None = None


class Project(_Model):
    id: Slug
    name: str
    facts: tuple[Fact, ...]
    url: str | None = None
    start: YearMonth | None = None
    end: EndDate | None = None


class Skill(_Model):
    id: Slug
    name: str
    category: str
    aliases: tuple[str, ...] = ()
    level: SkillLevel | None = None
    first_used: YearMonth | None = None
    last_used: EndDate | None = None
    must_include: bool = False
    group: str | None = None
    group_label: str | None = None


class Education(_Model):
    id: Slug
    institution: str
    credential: str
    end: YearMonth | None = None
    details: tuple[str, ...] = ()


class Certification(_Model):
    id: Slug
    name: str
    issuer: str
    issued: YearMonth | None = None
    expires: YearMonth | None = None


class Interest(_Model):
    id: Slug
    text: str
    must_include: bool = False


class Leadership(_Model):
    """An office held outside paid work: a club, a team, a volunteer group."""

    id: Slug
    text: str
    must_include: bool = False


class FactSheet(_Model):
    version: str
    basics: Basics
    roles: tuple[Role, ...]
    skills: tuple[Skill, ...]
    education: tuple[Education, ...]
    projects: tuple[Project, ...] = ()
    certifications: tuple[Certification, ...] = ()
    interests: tuple[Interest, ...] = ()
    leadership: tuple[Leadership, ...] = ()
    voice_samples: tuple[str, ...] = ()

    def iter_facts(self) -> Iterator[tuple[str, Fact]]:
        """Yield ``(owner_id, fact)`` for every fact, roles first, in file order.

        ``owner_id`` is the ID of the role or project the fact sits under.
        """
        for role in self.roles:
            for fact in role.facts:
                yield role.id, fact
        for project in self.projects:
            for fact in project.facts:
                yield project.id, fact
