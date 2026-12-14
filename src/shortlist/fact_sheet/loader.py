"""Load a fact sheet, or refuse to.

Loading runs in three stages, and each stage must pass before the next runs:

1. Read the YAML, rejecting duplicate keys.
2. Check the document against ``schemas/fact_sheet.schema.json``.
3. Check the rules a schema cannot express: unique IDs, skill references,
   metrics present in their text, and date order.

A failure raises ``FactSheetError`` carrying every issue found in that stage,
so the owner can fix a hand-edited file in one pass.
"""

from collections.abc import Hashable, Iterable, Iterator, Sequence
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from shortlist._base import model_issues
from shortlist.errors import FactSheetError, Issue
from shortlist.fact_sheet.models import Fact, FactSheet, Project, Role
from shortlist.schemas import schema_issues

SCHEMA_NAME = "fact_sheet"


def load_fact_sheet(path: Path) -> FactSheet:
    """Read and validate the fact sheet at ``path``."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise FactSheetError(
            [Issue("file", "", f"cannot read {path}: {error.strerror}")]
        ) from error
    return fact_sheet_from_text(text)


def fact_sheet_from_text(text: str) -> FactSheet:
    """Validate the YAML text of a fact sheet, such as one read from S3."""
    try:
        # Safe: _UniqueKeyLoader is a SafeLoader and constructs only plain data.
        raw = yaml.load(text, Loader=_UniqueKeyLoader)
    except yaml.YAMLError as error:
        raise FactSheetError([Issue("yaml", "", " ".join(str(error).split()))]) from error
    return parse_fact_sheet(raw)


def parse_fact_sheet(raw: object) -> FactSheet:
    """Validate an already-parsed document and return the typed fact sheet."""
    issues = schema_issues(SCHEMA_NAME, raw)
    if issues:
        raise FactSheetError(issues)

    try:
        sheet = FactSheet.model_validate(raw)
    except ValidationError as error:
        # Reaching here means the models and the schema disagree: a bug in this
        # package, not in the owner's file. Fail closed rather than guess.
        raise FactSheetError(model_issues(error)) from error

    issues = [*_duplicate_ids(sheet), *_fact_issues(sheet), *_date_order(sheet)]
    if issues:
        raise FactSheetError(issues)
    return sheet


class _UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader that rejects a mapping with a repeated key.

    Plain YAML keeps the last value, which would let one title or date
    silently replace another in the source of truth.
    """

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Hashable, Any]:
        seen: set[Hashable] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in seen:
                raise yaml.constructor.ConstructorError(
                    None, None, f"duplicate key {key!r}", key_node.start_mark
                )
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def _located_facts(sheet: FactSheet) -> Iterator[tuple[str, Fact]]:
    """Yield ``(path, fact)`` for every fact, in the order ``iter_facts`` uses."""
    groups: tuple[tuple[str, Sequence[Role | Project]], ...] = (
        ("roles", sheet.roles),
        ("projects", sheet.projects),
    )
    for kind, owners in groups:
        for owner_index, owner in enumerate(owners):
            for fact_index, fact in enumerate(owner.facts):
                yield f"{kind}/{owner_index}/facts/{fact_index}", fact


def _repeats(kind: str, located_ids: Iterable[tuple[str, str]]) -> Iterator[Issue]:
    first_seen: dict[str, str] = {}
    for path, item_id in located_ids:
        if item_id in first_seen:
            yield Issue(
                "duplicate-id",
                path,
                f"{kind} ID {item_id!r} is already used at {first_seen[item_id]}",
            )
        else:
            first_seen[item_id] = path


def _duplicate_ids(sheet: FactSheet) -> Iterator[Issue]:
    """Each ID must name exactly one thing within its kind.

    Fact IDs are unique across the whole sheet, not just within a role, because
    approved resumes and summary citations refer to a fact by ID alone.
    """
    yield from _repeats("role", ((f"roles/{i}/id", r.id) for i, r in enumerate(sheet.roles)))
    yield from _repeats(
        "project", ((f"projects/{i}/id", p.id) for i, p in enumerate(sheet.projects))
    )
    yield from _repeats("fact", ((f"{path}/id", fact.id) for path, fact in _located_facts(sheet)))
    yield from _repeats("skill", ((f"skills/{i}/id", s.id) for i, s in enumerate(sheet.skills)))
    yield from _repeats(
        "education", ((f"education/{i}/id", e.id) for i, e in enumerate(sheet.education))
    )
    yield from _repeats(
        "certification",
        ((f"certifications/{i}/id", c.id) for i, c in enumerate(sheet.certifications)),
    )
    yield from _repeats(
        "interest", ((f"interests/{i}/id", x.id) for i, x in enumerate(sheet.interests))
    )
    yield from _repeats(
        "leadership", ((f"leadership/{i}/id", x.id) for i, x in enumerate(sheet.leadership))
    )
    yield from _repeats(
        "headline",
        ((f"basics/headlines/{i}/id", h.id) for i, h in enumerate(sheet.basics.headlines)),
    )


def _fact_issues(sheet: FactSheet) -> Iterator[Issue]:
    """Each fact may cite only declared skills, and must contain its own metrics.

    Hard check 3 requires a rephrase to keep every metric verbatim; that is
    only meaningful if each declared metric really appears in the fact's text.
    """
    known_skills = {skill.id for skill in sheet.skills}
    for path, fact in _located_facts(sheet):
        for index, skill_id in enumerate(fact.skills):
            if skill_id not in known_skills:
                yield Issue(
                    "unknown-skill",
                    f"{path}/skills/{index}",
                    f"fact {fact.id!r} cites skill {skill_id!r}, which is not in skills",
                )
        for index, metric in enumerate(fact.metrics):
            if metric not in fact.text:
                yield Issue(
                    "metric-not-in-text",
                    f"{path}/metrics/{index}",
                    f"fact {fact.id!r} declares metric {metric!r}, which is not in its text",
                )


def _date_order(sheet: FactSheet) -> Iterator[Issue]:
    """An end date must not come before its start date.

    Dates are ``YYYY-MM`` strings, so plain string comparison orders them.
    """
    spans: list[tuple[str, str | None, str | None]] = [
        *((f"roles/{i}/end", r.start, r.end) for i, r in enumerate(sheet.roles)),
        *((f"projects/{i}/end", p.start, p.end) for i, p in enumerate(sheet.projects)),
        *((f"skills/{i}/last_used", s.first_used, s.last_used) for i, s in enumerate(sheet.skills)),
        *(
            (f"certifications/{i}/expires", c.issued, c.expires)
            for i, c in enumerate(sheet.certifications)
        ),
    ]
    for path, start, end in spans:
        if start is not None and end is not None and end != "present" and end < start:
            yield Issue("date-order", path, f"{end} is before the start date {start}")
