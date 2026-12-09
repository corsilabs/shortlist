"""Rules for text a model wrote: bullet rephrases and summary sentences.

Hard check 3 says such text must keep every number exactly and add no
technology beyond the cited fact's skills and their aliases. These rules are
deliberately conservative. They can reject an honest rephrase (the draft is
then repaired, or falls back to the canonical text), but they do not let a
changed number or a borrowed skill through.

Known limit: a technology that is not in the fact sheet, written in lower case
or as the first word of a sentence, is not caught here. The grounding layer
that runs after the hard checks is the backstop for that.
"""

import re
from collections.abc import Iterable, Iterator, Sequence

from shortlist.errors import Issue
from shortlist.fact_sheet import FactSheetIndex
from shortlist.fact_sheet.models import Fact, Skill

# Includes curly quotes, written as escapes so they are visible in review.
_EDGE_PUNCTUATION = ".,;:!?()[]{}\"'\u2018\u2019\u201c\u201d"
_SENTENCE_END = (".", "!", "?")
_WORD_PARTS = re.compile(r"[-/]")


def check_wording(
    text: str,
    sources: Sequence[Fact],
    index: FactSheetIndex,
    *,
    path: str,
    require_metrics: bool,
    flag_new_terms: bool,
) -> Iterator[Issue]:
    """Check model-written ``text`` against the facts it claims to restate.

    ``require_metrics`` demands every metric of every source verbatim (bullets).
    ``flag_new_terms`` rejects capitalised words absent from the sources
    (bullets, which stay close to their fact; not summaries, which are prose).
    """
    source_text = " ".join(fact.text for fact in sources)
    allowed_ids = {skill_id for fact in sources for skill_id in fact.skills}

    if require_metrics:
        for fact in sources:
            for metric in fact.metrics:
                if metric not in text:
                    yield Issue("metric-dropped", path, f"metric {metric!r} of fact {fact.id!r}")

    # Blank out permitted skill names first, so "AWS Lambda" on a Lambda fact
    # is not then mistaken for a mention of the separate skill "AWS".
    allowed_terms = [
        term
        for skill_id in allowed_ids
        if skill_id in index.skills
        for term in skill_terms(index.skills[skill_id])
    ]
    remaining = _blank(text, allowed_terms)

    for skill in index.sheet.skills:
        if skill.id in allowed_ids:
            continue
        borrowed = [
            term
            for term in skill_terms(skill)
            if _mentions(remaining, term) and not _mentions(source_text, term)
        ]
        if borrowed:
            yield Issue(
                "foreign-skill",
                path,
                f"{borrowed[0]!r} (skill {skill.id!r}) is not listed by the cited fact",
            )
            remaining = _blank(remaining, borrowed)

    source_words = {part.lower() for word in _words(source_text) for part in _parts(word)}
    at_sentence_start = True
    for raw in remaining.split():
        word = raw.strip(_EDGE_PUNCTUATION)
        if not word:
            continue
        if any(char.isdigit() for char in word):
            if not _mentions(source_text, word):
                yield Issue("number-added", path, f"{word!r} is not in the cited fact")
        elif flag_new_terms:
            for position, part in enumerate(_parts(word)):
                opens_sentence = at_sentence_start and position == 0
                if (
                    _looks_like_a_name(part)
                    and not opens_sentence
                    and part.lower() not in source_words
                ):
                    yield Issue(
                        "new-term", path, f"{part!r} is not in the cited fact or its skills"
                    )
        at_sentence_start = raw.endswith(_SENTENCE_END)


def skill_terms(skill: Skill) -> tuple[str, ...]:
    """Every name the fact sheet declares for a skill."""
    return (skill.name, *skill.aliases)


def _term_pattern(term: str) -> re.Pattern[str]:
    # Whole-term match: "S3" must not match inside "S30", nor "Lambda" inside "Lambdas".
    return re.compile(rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", re.IGNORECASE)


def _mentions(text: str, term: str) -> bool:
    return _term_pattern(term).search(text) is not None


def _blank(text: str, terms: Iterable[str]) -> str:
    for term in sorted(terms, key=len, reverse=True):
        text = _term_pattern(term).sub(" ", text)
    return text


def _words(text: str) -> Iterator[str]:
    for raw in text.split():
        word = raw.strip(_EDGE_PUNCTUATION)
        if word:
            yield word


def _parts(word: str) -> list[str]:
    return [part for part in _WORD_PARTS.split(word) if part]


def _looks_like_a_name(part: str) -> bool:
    """True for words with a capital letter: proper nouns, acronyms, product names."""
    return any(char.isupper() for char in part)
