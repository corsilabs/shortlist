"""Finding declared terms (skill names, aliases, posting keywords) in text.

Matching is whole-term and case-insensitive, because that is how a recruiter's
search behaves: "S3" must not match inside "S30", nor "Lambda" inside "Lambdas".
"""

import re
from collections.abc import Iterable

from shortlist.fact_sheet.models import Skill


def skill_terms(skill: Skill) -> tuple[str, ...]:
    """Every name the fact sheet declares for a skill."""
    return (skill.name, *skill.aliases)


def term_pattern(term: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", re.IGNORECASE)


def mentions(text: str, term: str) -> bool:
    return term_pattern(term).search(text) is not None


def blank(text: str, terms: Iterable[str]) -> str:
    """Replace every occurrence of ``terms`` with a space, longest term first.

    Longest first so that removing "AWS Lambda" does not leave a stray "Lambda"
    behind to be mistaken for a second mention.
    """
    for term in sorted(terms, key=len, reverse=True):
        text = term_pattern(term).sub(" ", text)
    return text
