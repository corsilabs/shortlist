"""Hard checks 1, 3, 4 and 5: what the model's selection may contain."""

from collections.abc import Container, Iterator, Sequence
from dataclasses import dataclass

from pydantic import ValidationError

from shortlist._base import model_issues
from shortlist.errors import Issue
from shortlist.fact_sheet import FactSheet, FactSheetIndex
from shortlist.schemas import schema_issues
from shortlist.selection import Bullet, Selection
from shortlist.terms import skill_terms
from shortlist.validation.results import CheckResult, Status, result, skipped
from shortlist.validation.wording import check_wording

SCHEMA_NAME = "resume_selection"
_DEPEND_ON_PARSING = (3, 4, 5, 13)


@dataclass(frozen=True)
class SelectionReport:
    selection: Selection | None
    """The parsed selection, or ``None`` if it did not match the schema."""
    results: tuple[CheckResult, ...]

    @property
    def passed(self) -> bool:
        return all(check.status is Status.PASSED for check in self.results)


def validate_selection(raw: object, sheet: FactSheet) -> SelectionReport:
    """Run hard checks 1, 3, 4, 5 and 13 on a model's raw output."""
    issues = schema_issues(SCHEMA_NAME, raw)
    if issues:
        return _unparsed(issues)
    try:
        selection = Selection.model_validate(raw)
    except ValidationError as error:
        # The models and the schema disagree: a bug here, so fail closed.
        return _unparsed(model_issues(error))

    index = FactSheetIndex.build(sheet)
    return SelectionReport(
        selection,
        (
            result(1, _references(selection, index)),
            result(3, _rephrases(selection, index)),
            result(4, _skills(selection, index)),
            result(5, _summary(selection, index)),
            result(13, _must_include(selection, index)),
        ),
    )


def _unparsed(issues: Sequence[Issue]) -> SelectionReport:
    return SelectionReport(None, (result(1, issues), *map(skipped, _DEPEND_ON_PARSING)))


def _located_bullets(selection: Selection) -> Iterator[tuple[str, Bullet]]:
    for role_index, role in enumerate(selection.roles):
        for bullet_index, bullet in enumerate(role.bullets):
            yield f"roles/{role_index}/bullets/{bullet_index}", bullet
    for project_index, project in enumerate(selection.projects):
        for bullet_index, bullet in enumerate(project.bullets):
            yield f"projects/{project_index}/bullets/{bullet_index}", bullet


def _references(selection: Selection, index: FactSheetIndex) -> Iterator[Issue]:
    """Check 1: every ID exists, sits under the right employer or project, and is used once."""
    if selection.fact_sheet_version != index.sheet.version:
        yield Issue(
            "version-mismatch",
            "fact_sheet_version",
            f"drafted against {selection.fact_sheet_version!r}, "
            f"but the fact sheet is {index.sheet.version!r}",
        )
    if selection.headline_id is not None and selection.headline_id not in index.headlines:
        yield Issue("unknown-headline", "headline_id", f"no headline {selection.headline_id!r}")

    owners = [
        *(
            (f"roles/{i}", "role", r.role_id, r.role_id in index.roles, r.bullets)
            for i, r in enumerate(selection.roles)
        ),
        *(
            (f"projects/{i}", "project", p.project_id, p.project_id in index.projects, p.bullets)
            for i, p in enumerate(selection.projects)
        ),
    ]
    seen_owners: set[tuple[str, str]] = set()
    seen_facts: set[str] = set()
    for path, kind, owner_id, known, bullets in owners:
        if (kind, owner_id) in seen_owners:
            yield Issue("duplicate-selection", f"{path}/{kind}_id", f"{kind} {owner_id!r} twice")
        seen_owners.add((kind, owner_id))
        if not known:
            yield Issue(f"unknown-{kind}", f"{path}/{kind}_id", f"no {kind} {owner_id!r}")
        for bullet_index, bullet in enumerate(bullets):
            bullet_path = f"{path}/bullets/{bullet_index}/fact_id"
            if bullet.fact_id in seen_facts:
                yield Issue("duplicate-selection", bullet_path, f"fact {bullet.fact_id!r} twice")
            seen_facts.add(bullet.fact_id)
            if bullet.fact_id not in index.facts:
                yield Issue("unknown-fact", bullet_path, f"no fact {bullet.fact_id!r}")
            elif known and not _fact_belongs(bullet.fact_id, kind, owner_id, index):
                yield Issue(
                    "fact-not-under-owner",
                    bullet_path,
                    f"fact {bullet.fact_id!r} belongs to "
                    f"{index.fact_owner[bullet.fact_id]!r}, not {owner_id!r}",
                )

    seen_employers: dict[str, int] = {}
    for position, chosen in enumerate(selection.roles):
        role = index.roles.get(chosen.role_id)
        if role is None:
            continue
        first = seen_employers.setdefault(role.employer, position)
        if first != position and selection.roles[first].role_id != chosen.role_id:
            yield Issue(
                "duplicate-selection",
                f"roles/{position}/role_id",
                f"same employer as roles/{first}; an employer prints as one block, "
                "so list its bullets in one entry",
            )

    for position, entry_id in enumerate(selection.education_ids):
        if entry_id not in index.education:
            yield Issue("unknown-education", f"education_ids/{position}", f"no entry {entry_id!r}")
    for position, cert_id in enumerate(selection.certification_ids):
        if cert_id not in index.certifications:
            yield Issue(
                "unknown-certification", f"certification_ids/{position}", f"no entry {cert_id!r}"
            )
    yield from _known_once("interest", "interest_ids", selection.interest_ids, index.interests)
    yield from _known_once(
        "leadership", "leadership_ids", selection.leadership_ids, index.leadership
    )


def _known_once(
    kind: str, field: str, chosen: Sequence[str], declared: Container[str]
) -> Iterator[Issue]:
    """Each chosen ID is on the fact sheet and is chosen once."""
    seen: set[str] = set()
    for position, entry_id in enumerate(chosen):
        if entry_id not in declared:
            yield Issue(f"unknown-{kind}", f"{field}/{position}", f"no {kind} {entry_id!r}")
        if entry_id in seen:
            yield Issue("duplicate-selection", f"{field}/{position}", f"{kind} {entry_id!r} twice")
        seen.add(entry_id)


def _fact_belongs(fact_id: str, kind: str, owner_id: str, index: FactSheetIndex) -> bool:
    """A project owns its own facts. A role entry may use any fact from the same employer.

    An employer prints as one block listing every title with its real dates,
    so a bullet from an earlier title there is not misdated (decision D26).
    """
    fact_owner = index.fact_owner[fact_id]
    if fact_owner == owner_id:
        return True
    if kind != "role" or fact_owner not in index.roles:
        return False
    return index.roles[fact_owner].employer == index.roles[owner_id].employer


def _rephrases(selection: Selection, index: FactSheetIndex) -> Iterator[Issue]:
    """Check 3: a rephrase keeps every number and adds no technology."""
    for path, bullet in _located_bullets(selection):
        fact = index.facts.get(bullet.fact_id)
        if bullet.rephrase is None or fact is None:
            continue  # nothing rewritten, or check 1 already reported the ID
        yield from check_wording(
            bullet.rephrase,
            [fact],
            index,
            path=f"{path}/rephrase",
            require_metrics=True,
            flag_new_terms=True,
        )


def _skills(selection: Selection, index: FactSheetIndex) -> Iterator[Issue]:
    """Check 4: each skill is in the fact sheet and shown under a declared name."""
    seen: set[str] = set()
    for position, chosen in enumerate(selection.skills):
        path = f"skills/{position}"
        if chosen.skill_id in seen:
            yield Issue(
                "duplicate-selection", f"{path}/skill_id", f"skill {chosen.skill_id!r} twice"
            )
        seen.add(chosen.skill_id)
        skill = index.skills.get(chosen.skill_id)
        if skill is None:
            yield Issue("unknown-skill", f"{path}/skill_id", f"no skill {chosen.skill_id!r}")
        elif chosen.display_as is not None and chosen.display_as not in skill_terms(skill):
            yield Issue(
                "bad-display-as",
                f"{path}/display_as",
                f"{chosen.display_as!r} is not the name or an alias of {skill.id!r}",
            )


def _must_include(selection: Selection, index: FactSheetIndex) -> Iterator[Issue]:
    """Check 13: everything the owner marked ``must_include`` is printed.

    A fact counts only as a bullet. Citing it in the summary does not print it.
    """
    bullets = {bullet.fact_id for _, bullet in _located_bullets(selection)}
    for _, fact in index.sheet.iter_facts():
        if fact.must_include and fact.id not in bullets:
            yield Issue("must-include-missing", "roles", f"fact {fact.id!r} is marked must_include")
    chosen = {skill.skill_id for skill in selection.skills}
    for skill in index.sheet.skills:
        if skill.must_include and skill.id not in chosen:
            yield Issue(
                "must-include-missing", "skills", f"skill {skill.id!r} is marked must_include"
            )
    for interest in index.sheet.interests:
        if interest.must_include and interest.id not in selection.interest_ids:
            yield Issue(
                "must-include-missing",
                "interest_ids",
                f"interest {interest.id!r} is marked must_include",
            )
    for entry in index.sheet.leadership:
        if entry.must_include and entry.id not in selection.leadership_ids:
            yield Issue(
                "must-include-missing",
                "leadership_ids",
                f"leadership entry {entry.id!r} is marked must_include",
            )


def _summary(selection: Selection, index: FactSheetIndex) -> Iterator[Issue]:
    """Check 5: each summary sentence cites real facts and stays within them."""
    for position, sentence in enumerate(selection.summary):
        path = f"summary/{position}"
        cited = []
        for fact_position, fact_id in enumerate(sentence.fact_ids):
            if fact_id in index.facts:
                cited.append(index.facts[fact_id])
            else:
                yield Issue(
                    "unknown-fact", f"{path}/fact_ids/{fact_position}", f"no fact {fact_id!r}"
                )
        if cited:
            yield from check_wording(
                sentence.text,
                cited,
                index,
                path=f"{path}/text",
                require_metrics=False,
                flag_new_terms=False,
            )
