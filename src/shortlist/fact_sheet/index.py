"""Lookup tables over a loaded fact sheet.

The loader guarantees IDs are unique within their kind, so each mapping here
is lossless.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from shortlist.fact_sheet.models import (
    Certification,
    Education,
    Fact,
    FactSheet,
    Headline,
    Interest,
    Leadership,
    Project,
    Role,
    Skill,
)

PRESENT = "present"


def recency(role: Role) -> tuple[str, str]:
    """Sort key: current roles first, then by end date, then by start date."""
    end = role.end or role.start
    return ("9999-12" if end == PRESENT else end, role.start)


@dataclass(frozen=True)
class FactSheetIndex:
    sheet: FactSheet
    roles: Mapping[str, Role]
    projects: Mapping[str, Project]
    skills: Mapping[str, Skill]
    education: Mapping[str, Education]
    certifications: Mapping[str, Certification]
    interests: Mapping[str, Interest]
    leadership: Mapping[str, Leadership]
    headlines: Mapping[str, Headline]
    facts: Mapping[str, Fact]
    fact_owner: Mapping[str, str]
    """Fact ID to the ID of the role or project it sits under."""
    employer_roles: Mapping[str, tuple[Role, ...]]
    """Employer name to every role held there, newest first.

    Roles whose ``employer`` is spelled identically print as one block that
    lists every title with its own dates and shares one bullet list.
    """

    @classmethod
    def build(cls, sheet: FactSheet) -> "FactSheetIndex":
        facts: dict[str, Fact] = {}
        fact_owner: dict[str, str] = {}
        for owner_id, fact in sheet.iter_facts():
            facts[fact.id] = fact
            fact_owner[fact.id] = owner_id
        by_employer: dict[str, list[Role]] = {}
        for role in sheet.roles:
            by_employer.setdefault(role.employer, []).append(role)
        return cls(
            sheet=sheet,
            roles={role.id: role for role in sheet.roles},
            projects={project.id: project for project in sheet.projects},
            skills={skill.id: skill for skill in sheet.skills},
            education={entry.id: entry for entry in sheet.education},
            certifications={cert.id: cert for cert in sheet.certifications},
            interests={interest.id: interest for interest in sheet.interests},
            leadership={entry.id: entry for entry in sheet.leadership},
            headlines={headline.id: headline for headline in sheet.basics.headlines},
            facts=facts,
            fact_owner=fact_owner,
            employer_roles={
                employer: tuple(sorted(roles, key=recency, reverse=True))
                for employer, roles in by_employer.items()
            },
        )
