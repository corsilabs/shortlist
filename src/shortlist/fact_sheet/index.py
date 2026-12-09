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
    Project,
    Role,
    Skill,
)


@dataclass(frozen=True)
class FactSheetIndex:
    sheet: FactSheet
    roles: Mapping[str, Role]
    projects: Mapping[str, Project]
    skills: Mapping[str, Skill]
    education: Mapping[str, Education]
    certifications: Mapping[str, Certification]
    headlines: Mapping[str, Headline]
    facts: Mapping[str, Fact]
    fact_owner: Mapping[str, str]
    """Fact ID to the ID of the role or project it sits under."""

    @classmethod
    def build(cls, sheet: FactSheet) -> "FactSheetIndex":
        facts: dict[str, Fact] = {}
        fact_owner: dict[str, str] = {}
        for owner_id, fact in sheet.iter_facts():
            facts[fact.id] = fact
            fact_owner[fact.id] = owner_id
        return cls(
            sheet=sheet,
            roles={role.id: role for role in sheet.roles},
            projects={project.id: project for project in sheet.projects},
            skills={skill.id: skill for skill in sheet.skills},
            education={entry.id: entry for entry in sheet.education},
            certifications={cert.id: cert for cert in sheet.certifications},
            headlines={headline.id: headline for headline in sheet.basics.headlines},
            facts=facts,
            fact_owner=fact_owner,
        )
