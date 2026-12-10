"""What a tailored selection changes, compared by ID.

The comparison is made on the data, not on rendered text: a bullet is the same
bullet if it cites the same fact, whatever its wording. That keeps "added",
"removed" and "moved" exact, and leaves wording to the word-level diff of each
rephrase against the fact it restates.

The base resume is itself a selection: the owner's general-purpose choice of
facts, checked against the same fact sheet as the tailored one.
"""

from collections.abc import Iterator, Sequence
from difflib import SequenceMatcher
from typing import Literal

from shortlist._base import FrozenModel, Slug
from shortlist.fact_sheet import FactSheetIndex
from shortlist.selection import Bullet, Selection, SkillSelection


class WordChange(FrozenModel):
    """A run of words that the rephrase kept, removed from the fact, or added to it."""

    op: Literal["same", "removed", "added"]
    text: str


class Rephrase(FrozenModel):
    fact_id: Slug
    changes: tuple[WordChange, ...]


class BlockDiff(FrozenModel):
    """Bullet changes under one employer or one project."""

    kind: Literal["employer", "project"]
    name: str
    """The employer or project name, copied from the fact sheet."""
    status: Literal["added", "removed", "kept"]
    added: tuple[Slug, ...] = ()
    removed: tuple[Slug, ...] = ()
    moved: tuple[Slug, ...] = ()
    """Bullets in both resumes whose order relative to the others changed."""


class SkillRename(FrozenModel):
    skill_id: Slug
    base: str
    tailored: str


class SkillDiff(FrozenModel):
    added: tuple[Slug, ...] = ()
    removed: tuple[Slug, ...] = ()
    renamed: tuple[SkillRename, ...] = ()


class ListDiff(FrozenModel):
    section: Literal["education", "certifications", "leadership", "interests"]
    added: tuple[Slug, ...] = ()
    removed: tuple[Slug, ...] = ()


class BaseComparison(FrozenModel):
    base_headline_id: Slug | None
    tailored_headline_id: Slug | None
    summary_changed: bool
    blocks: tuple[BlockDiff, ...]
    """Only employers and projects where something changed."""
    skills: SkillDiff
    sections: tuple[ListDiff, ...]
    """Only sections where something changed."""

    @property
    def headline_changed(self) -> bool:
        return self.base_headline_id != self.tailored_headline_id


class ResumeDiff(FrozenModel):
    rephrases: tuple[Rephrase, ...]
    """Every tailored bullet whose wording differs from its fact."""
    base: BaseComparison | None
    """``None`` when no base resume was given."""


def diff_resume(
    tailored: Selection, index: FactSheetIndex, base: Selection | None = None
) -> ResumeDiff:
    """Describe ``tailored``, and what it changes from ``base`` if one is given.

    Call only after hard check 1 has passed on each selection: an ID that is
    not in the fact sheet raises ``KeyError``.
    """
    return ResumeDiff(
        rephrases=tuple(_rephrases(tailored, index)),
        base=None if base is None else _compare(base, tailored, index),
    )


def word_changes(before: str, after: str) -> tuple[WordChange, ...]:
    """Word-level differences that turn ``before`` into ``after``."""
    old, new = before.split(), after.split()
    changes: list[WordChange] = []
    # autojunk off: its heuristic can skip frequent words in long texts.
    matcher = SequenceMatcher(None, old, new, autojunk=False)
    for op, old_start, old_end, new_start, new_end in matcher.get_opcodes():
        if op == "equal":
            changes.append(WordChange(op="same", text=" ".join(old[old_start:old_end])))
            continue
        if old_end > old_start:
            changes.append(WordChange(op="removed", text=" ".join(old[old_start:old_end])))
        if new_end > new_start:
            changes.append(WordChange(op="added", text=" ".join(new[new_start:new_end])))
    return tuple(changes)


def _rephrases(selection: Selection, index: FactSheetIndex) -> Iterator[Rephrase]:
    for _, _, bullets in _blocks(selection, index):
        for bullet in bullets:
            fact_text = index.facts[bullet.fact_id].text
            if bullet.rephrase is not None and bullet.rephrase != fact_text:
                yield Rephrase(
                    fact_id=bullet.fact_id, changes=word_changes(fact_text, bullet.rephrase)
                )


_BlockKey = tuple[Literal["employer", "project"], str]


def _blocks(
    selection: Selection, index: FactSheetIndex
) -> Iterator[tuple[_BlockKey, str, Sequence[Bullet]]]:
    """Yield ``(key, printed name, bullets)`` for each employer and project.

    Roles are keyed by employer, not role ID: a selection names an employer by
    any one of the roles held there, so two selections can name the same block
    differently.
    """
    for role in selection.roles:
        employer = index.roles[role.role_id].employer
        yield ("employer", employer), employer, role.bullets
    for project in selection.projects:
        name = index.projects[project.project_id].name
        yield ("project", project.project_id), name, project.bullets


def _compare(base: Selection, tailored: Selection, index: FactSheetIndex) -> BaseComparison:
    return BaseComparison(
        base_headline_id=base.headline_id,
        tailored_headline_id=tailored.headline_id,
        summary_changed=base.summary != tailored.summary,
        blocks=tuple(_block_diffs(base, tailored, index)),
        skills=_skill_diff(base.skills, tailored.skills, index),
        sections=tuple(
            diff
            for diff in (
                _list_diff("education", base.education_ids, tailored.education_ids),
                _list_diff("certifications", base.certification_ids, tailored.certification_ids),
                _list_diff("leadership", base.leadership_ids, tailored.leadership_ids),
                _list_diff("interests", base.interest_ids, tailored.interest_ids),
            )
            if diff.added or diff.removed
        ),
    )


def _block_diffs(
    base: Selection, tailored: Selection, index: FactSheetIndex
) -> Iterator[BlockDiff]:
    """Changed blocks: the tailored resume's in its order, then those it dropped."""
    before = {key: (name, _fact_ids(bullets)) for key, name, bullets in _blocks(base, index)}
    after = {key: (name, _fact_ids(bullets)) for key, name, bullets in _blocks(tailored, index)}

    for key, (name, new) in after.items():
        if key not in before:
            yield BlockDiff(kind=key[0], name=name, status="added", added=new)
            continue
        old = before[key][1]
        diff = BlockDiff(
            kind=key[0],
            name=name,
            status="kept",
            added=tuple(fact_id for fact_id in new if fact_id not in old),
            removed=tuple(fact_id for fact_id in old if fact_id not in new),
            moved=_moved(old, new),
        )
        if diff.added or diff.removed or diff.moved:
            yield diff
    for key, (name, old) in before.items():
        if key not in after:
            yield BlockDiff(kind=key[0], name=name, status="removed", removed=old)


def _fact_ids(bullets: Sequence[Bullet]) -> tuple[str, ...]:
    return tuple(bullet.fact_id for bullet in bullets)


def _moved(old: Sequence[str], new: Sequence[str]) -> tuple[str, ...]:
    """Bullets in both lists that are out of their old relative order.

    The bullets that kept their relative order form a common subsequence; the
    rest are reported as moved, in the order the tailored resume prints them.
    """
    old_common = [fact_id for fact_id in old if fact_id in new]
    new_common = [fact_id for fact_id in new if fact_id in old]
    matcher = SequenceMatcher(None, old_common, new_common, autojunk=False)
    in_place = {
        new_common[block.b + offset]
        for block in matcher.get_matching_blocks()
        for offset in range(block.size)
    }
    return tuple(fact_id for fact_id in new_common if fact_id not in in_place)


def _skill_diff(
    base: Sequence[SkillSelection], tailored: Sequence[SkillSelection], index: FactSheetIndex
) -> SkillDiff:
    def shown(skills: Sequence[SkillSelection]) -> dict[str, str]:
        return {
            chosen.skill_id: chosen.display_as or index.skills[chosen.skill_id].name
            for chosen in skills
        }

    before, after = shown(base), shown(tailored)
    return SkillDiff(
        added=tuple(skill_id for skill_id in after if skill_id not in before),
        removed=tuple(skill_id for skill_id in before if skill_id not in after),
        renamed=tuple(
            SkillRename(skill_id=skill_id, base=before[skill_id], tailored=name)
            for skill_id, name in after.items()
            if skill_id in before and before[skill_id] != name
        ),
    )


def _list_diff(
    section: Literal["education", "certifications", "leadership", "interests"],
    base: Sequence[str],
    tailored: Sequence[str],
) -> ListDiff:
    return ListDiff(
        section=section,
        added=tuple(item for item in tailored if item not in base),
        removed=tuple(item for item in base if item not in tailored),
    )
