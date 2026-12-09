"""The report shown beside a tailored resume: what changed, and keyword coverage.

``Report`` is data, for the tracker's review card later. ``to_markdown`` is the
readable form for local use. It quotes fact text, so it belongs in the output
folder with the resume files, not in a terminal or a log.
"""

from collections.abc import Iterable, Iterator, Sequence

from shortlist._base import FrozenModel
from shortlist.fact_sheet import FactSheetIndex
from shortlist.rendering import lay_out, plain_text, resolve
from shortlist.report.diff import BaseComparison, Rephrase, ResumeDiff, diff_resume
from shortlist.report.keywords import Keyword, KeywordReport, keyword_report
from shortlist.selection import Selection


class Report(FrozenModel):
    diff: ResumeDiff
    keywords: KeywordReport | None
    """``None`` when no posting terms were given."""


def build_report(
    tailored: Selection,
    index: FactSheetIndex,
    *,
    base: Selection | None = None,
    keywords: Iterable[str] | None = None,
) -> Report:
    """Build the report for ``tailored``.

    Call only after hard check 1 has passed on ``tailored`` and on ``base``.
    """
    coverage = None
    if keywords is not None:
        # Interests and leadership are left out: "Go Gators" is not evidence of the language Go.
        professional = resolve(tailored, index).model_copy(
            update={"interests": (), "leadership": ()}
        )
        resume_text = plain_text(lay_out(professional))
        coverage = keyword_report(keywords, tailored, index, resume_text)
    return Report(diff=diff_resume(tailored, index, base), keywords=coverage)


def to_markdown(report: Report, index: FactSheetIndex) -> str:
    lines = ["# Resume report", ""]
    if report.diff.base is not None:
        lines += _base_lines(report.diff.base, index)
    lines += _rephrase_lines(report.diff.rephrases)
    if report.keywords is not None:
        lines += _keyword_lines(report.keywords)
    return "\n".join(lines).rstrip() + "\n"


def _base_lines(base: BaseComparison, index: FactSheetIndex) -> list[str]:
    lines = ["## Changes from the base resume", ""]
    general: list[str] = []
    if base.headline_changed:
        general.append(
            f"- Headline: {_headline(base.base_headline_id, index)} → "
            f"{_headline(base.tailored_headline_id, index)}"
        )
    if base.summary_changed:
        general.append("- Summary: rewritten")
    skills = base.skills
    if skills.added:
        general.append(f"- Skills added: {_skill_names(skills.added, index)}")
    if skills.removed:
        general.append(f"- Skills removed: {_skill_names(skills.removed, index)}")
    general += [f"- Skill renamed: {rename.base} → {rename.tailored}" for rename in skills.renamed]
    for section in base.sections:
        label = section.section.capitalize()
        if section.added:
            general.append(f"- {label} added: {_ids(section.added)}")
        if section.removed:
            general.append(f"- {label} removed: {_ids(section.removed)}")
    if not general and not base.blocks:
        return [*lines, "No changes.", ""]
    lines += [*general, ""] if general else []

    notes = {"added": " (new section)", "removed": " (dropped)", "kept": ""}
    for block in base.blocks:
        lines += [f"### {block.name}{notes[block.status]}", ""]
        for label, fact_ids in (
            ("Added", block.added),
            ("Removed", block.removed),
            ("Moved", block.moved),
        ):
            lines += [f"- {label} `{fact_id}`: {index.facts[fact_id].text}" for fact_id in fact_ids]
        lines.append("")
    return lines


def _rephrase_lines(rephrases: Sequence[Rephrase]) -> list[str]:
    lines = ["## Reworded bullets", ""]
    if not rephrases:
        return [*lines, "None: every bullet is printed exactly as the fact sheet has it.", ""]
    lines += ["Struck-through words were removed from the fact; bold words were added.", ""]
    marks = {"same": "{}", "removed": "~~{}~~", "added": "**{}**"}
    for rephrase in rephrases:
        text = " ".join(marks[change.op].format(change.text) for change in rephrase.changes)
        lines += [f"- `{rephrase.fact_id}`: {text}"]
    return [*lines, ""]


def _keyword_lines(keywords: KeywordReport) -> list[str]:
    lines = ["## Posting keywords", ""]
    groups = (
        ("Covered", keywords.covered),
        ("You have it, the resume does not say it", keywords.available_unused),
        ("Gaps (not in your fact sheet; never added)", keywords.gaps),
    )
    for title, group in groups:
        lines += [f"### {title} ({len(group)})", ""]
        lines += list(_keyword_items(group)) or ["None."]
        lines.append("")
    return lines


def _keyword_items(group: Sequence[Keyword]) -> Iterator[str]:
    for keyword in group:
        notes = []
        if keyword.shown_as:
            notes.append(f"the resume says {keyword.shown_as}")
        if keyword.fact_ids:
            notes.append(f"unused facts: {_ids(keyword.fact_ids)}")
        suffix = f" ({'; '.join(notes)})" if notes else ""
        # The term is posting text: keep it inside a code span so it cannot act as markup.
        yield f"- `{keyword.term.replace('`', chr(39))}`{suffix}"


def _headline(headline_id: str | None, index: FactSheetIndex) -> str:
    return index.headlines[headline_id].text if headline_id else "none"


def _skill_names(skill_ids: Sequence[str], index: FactSheetIndex) -> str:
    return ", ".join(index.skills[skill_id].name for skill_id in skill_ids)


def _ids(ids: Sequence[str]) -> str:
    return ", ".join(f"`{item}`" for item in ids)
