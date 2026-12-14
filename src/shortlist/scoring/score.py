"""Score one screened posting, then apply the rules code enforces on the model's score.

The model proposes a score; code decides what it may not be. Three rules can
only lower a score, never raise it, and each says why on the result:

- a deal breaker the posting has keeps it below the threshold;
- a must-have the posting lacks keeps it below the threshold;
- a stated top of the pay range under the owner's minimum keeps it below the threshold.

The first two rest on lists the model copies from the profile. An entry that is
not in the profile word for word means the model invented one, and the reply
is rejected, the same way a resume citing an unknown fact ID is rejected.
"""

import json
from dataclasses import dataclass

from pydantic import ValidationError

from shortlist.discovery.models import Posting
from shortlist.llm import LanguageModel, ModelReply, ModelRequest
from shortlist.scoring.models import FitReply, Requirements
from shortlist.scoring.profile import ScoringProfile
from shortlist.scoring.prompt import INSTRUCTIONS, output_schema, posting_message

MAX_POSTING_CHARACTERS = 60_000
"""Longer postings are refused, not cut: a cut could drop the requirement that matters."""


class ScoringError(Exception):
    """The posting was not scored. It stays unscored and can be tried again.

    The message is safe to print: it never contains the posting or the profile.
    """


@dataclass(frozen=True)
class FitAssessment:
    score: int
    """The score after the rules. This one decides the Jobs list."""
    model_score: int
    listed: bool
    """At or above the threshold, so the posting appears in the Jobs list."""
    rationale: str
    requirements: Requirements
    knockout_questions: tuple[str, ...]
    lowered_because: tuple[str, ...]
    reply: ModelReply


def score_posting(
    posting: Posting,
    company: str,
    profile: ScoringProfile,
    context: str,
    model: LanguageModel,
) -> FitAssessment:
    """Ask ``model`` to score a posting that has already passed the injection screen.

    ``context`` is ``scoring_context(profile, sheet)``, built once per run.
    Raises ``ScoringError`` for a posting with no description or too long a one,
    and for a reply that is not valid; ``ModelError`` if the service fails.
    """
    if not posting.description:
        raise ScoringError("the posting has no description to score")
    if len(posting.description) > MAX_POSTING_CHARACTERS:
        raise ScoringError(
            f"the description is over {MAX_POSTING_CHARACTERS} characters; not scored"
        )
    message = posting_message(posting, company)
    reply = model.complete(ModelRequest(INSTRUCTIONS, context, message, output_schema()))
    fit = _parse(reply.text)
    _check_copied(fit.deal_breakers_hit, profile.search.deal_breakers, "deal breaker")
    _check_copied(fit.must_haves_missing, profile.search.must_have, "must-have")

    reasons = [f"deal breaker: {entry}" for entry in fit.deal_breakers_hit]
    reasons += [f"missing must-have: {entry}" for entry in fit.must_haves_missing]
    top = fit.requirements.salary_max_usd
    if profile.minimum_base_usd and top is not None and top < profile.minimum_base_usd:
        reasons.append(f"pay tops out at ${top:,}, under the ${profile.minimum_base_usd:,} minimum")

    score = min(fit.score, profile.threshold - 1) if reasons else fit.score
    score = max(score, 0)
    return FitAssessment(
        score=score,
        model_score=fit.score,
        listed=score >= profile.threshold,
        rationale=fit.rationale,
        requirements=fit.requirements,
        knockout_questions=fit.knockout_questions,
        lowered_because=tuple(reasons) if score < fit.score else (),
        reply=reply,
    )


def _parse(text: str) -> FitReply:
    try:
        return FitReply.model_validate(json.loads(text))
    except json.JSONDecodeError as error:
        raise ScoringError("the reply was not JSON") from error
    except ValidationError as error:
        fields = sorted({"/".join(str(p) for p in d["loc"]) for d in error.errors()})
        raise ScoringError(f"the reply did not match the schema at {', '.join(fields)}") from error


def _check_copied(entries: tuple[str, ...], allowed: tuple[str, ...], label: str) -> None:
    unknown = [entry for entry in entries if entry not in allowed]
    if unknown:
        raise ScoringError(f"the reply named {len(unknown)} {label}(s) not in the profile")
