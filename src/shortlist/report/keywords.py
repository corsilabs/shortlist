"""Which of a posting's terms the tailored resume covers.

Each term lands in one of three groups:

- covered: the resume text, interests and leadership aside, contains it. A hyphen and a
  space count as the same spelling;
- available but unused: the fact sheet has it, and the resume does not say it;
- gap: the fact sheet has nothing for it.

This is a report, never an edit. A gap is shown so the owner knows about it; no
code path adds a term to a resume because a posting asked for it.

The terms come from a posting, which is untrusted text. They are only ever
compared as strings and printed, and control characters are stripped first.

Known limit: "available" looks at skills and at the text of facts. A term found
only in an education entry or a certification name is reported as a gap.
"""

import re
from collections.abc import Iterable, Iterator

from shortlist._base import FrozenModel, Slug
from shortlist.fact_sheet import FactSheetIndex
from shortlist.selection import Selection
from shortlist.terms import blank, mentions, skill_terms

MAX_KEYWORDS = 200
MAX_KEYWORD_LENGTH = 80
EXACT_CASE_UP_TO = 2


class Keyword(FrozenModel):
    term: str
    """The term as the posting spells it."""
    skill_id: Slug | None = None
    """The fact-sheet skill this term names, if it is one."""
    shown_as: str | None = None
    """Set when the resume lists this skill under another of its names."""
    fact_ids: tuple[Slug, ...] = ()
    """Facts not on the resume that could cover the term."""


class KeywordReport(FrozenModel):
    covered: tuple[Keyword, ...] = ()
    available_unused: tuple[Keyword, ...] = ()
    gaps: tuple[Keyword, ...] = ()

    def for_manifest(self) -> dict[str, list[str]]:
        """The three groups as plain term lists, the shape the manifest stores."""
        return {
            "covered": [keyword.term for keyword in self.covered],
            "available_unused": [keyword.term for keyword in self.available_unused],
            "gaps": [keyword.term for keyword in self.gaps],
        }


def clean_keywords(raw: Iterable[str]) -> tuple[str, ...]:
    """Normalise untrusted terms: printable, single-spaced, unique, bounded.

    Blank entries, entries longer than ``MAX_KEYWORD_LENGTH`` (a sentence, not a
    term) and repeats that differ only in case are dropped. At most
    ``MAX_KEYWORDS`` are kept, in their original order.
    """
    seen: set[str] = set()
    kept: list[str] = []
    for entry in raw:
        printable = "".join(char if char.isprintable() else " " for char in entry)
        term = " ".join(printable.split())
        if not term or len(term) > MAX_KEYWORD_LENGTH or term.casefold() in seen:
            continue
        seen.add(term.casefold())
        kept.append(term)
        if len(kept) == MAX_KEYWORDS:
            break
    return tuple(kept)


def known_terms_in(posting_text: str, index: FactSheetIndex) -> tuple[str, ...]:
    """Fact-sheet skills that ``posting_text`` mentions, one term per skill.

    This finds only what the fact sheet already has a name for, so it can fill
    the first two groups of the report but never the gaps. Longer names are
    matched first: "AWS Lambda" in a posting counts as Lambda, not also as AWS.
    """
    declared = sorted(
        ((term, skill.id) for skill in index.sheet.skills for term in skill_terms(skill)),
        key=lambda pair: len(pair[0]),
        reverse=True,
    )
    remaining = posting_text
    found: dict[str, str] = {}
    for term, skill_id in declared:
        if mentions(remaining, term):
            found.setdefault(skill_id, term)
            remaining = blank(remaining, [term])
    return tuple(found[skill.id] for skill in index.sheet.skills if skill.id in found)


def keyword_report(
    keywords: Iterable[str], selection: Selection, index: FactSheetIndex, resume_text: str
) -> KeywordReport:
    """Sort ``keywords`` into the three groups for the resume ``selection`` produces.

    ``resume_text`` is the text the resume prints (``plain_text`` of its layout).
    """
    bullet_lists = [
        *(role.bullets for role in selection.roles),
        *(project.bullets for project in selection.projects),
    ]
    on_resume = {bullet.fact_id for bullets in bullet_lists for bullet in bullets}
    unused_facts = [fact for _, fact in index.sheet.iter_facts() if fact.id not in on_resume]
    skill_by_term = {
        term.casefold(): skill for skill in index.sheet.skills for term in skill_terms(skill)
    }

    covered: list[Keyword] = []
    available: list[Keyword] = []
    gaps: list[Keyword] = []
    for term in clean_keywords(keywords):
        skill = skill_by_term.get(term.casefold())
        if _says(resume_text, term):
            covered.append(Keyword(term=term, skill_id=skill.id if skill else None))
        elif skill is not None:
            available.append(
                Keyword(
                    term=term,
                    skill_id=skill.id,
                    shown_as=_first_mentioned(resume_text, skill_terms(skill)),
                    fact_ids=tuple(fact.id for fact in unused_facts if skill.id in fact.skills),
                )
            )
        else:
            fact_ids = tuple(fact.id for fact in unused_facts if _says(fact.text, term))
            if fact_ids:
                available.append(Keyword(term=term, fact_ids=fact_ids))
            else:
                gaps.append(Keyword(term=term))
    return KeywordReport(
        covered=tuple(covered), available_unused=tuple(available), gaps=tuple(gaps)
    )


def _says(text: str, term: str) -> bool:
    """Whether ``text`` contains ``term`` as a recruiter's search would find it.

    Whole-term and case-insensitive, with a hyphen and a space read as the same
    character: "proofs of concept" finds "proofs-of-concept". A one- or
    two-letter term must also match in case: "Go" and "R" are languages, and
    the "go" in "go-live" is not.
    """
    words = "[ -]".join(re.escape(word) for word in re.split("[ -]", term))
    pattern = re.compile(rf"(?<![A-Za-z0-9]){words}(?![A-Za-z0-9])", re.IGNORECASE)
    if len(term) <= EXACT_CASE_UP_TO:
        return any(match.group(0) == term for match in pattern.finditer(text))
    return pattern.search(text) is not None


def _first_mentioned(text: str, terms: Iterable[str]) -> str | None:
    return next(_mentioned(text, terms), None)


def _mentioned(text: str, terms: Iterable[str]) -> Iterator[str]:
    return (term for term in terms if mentions(text, term))
