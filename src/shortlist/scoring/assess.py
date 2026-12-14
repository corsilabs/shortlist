"""Everything that happens to a new or edited posting before the owner sees it.

1. A company the owner excluded is dropped by code, before anything is paid for.
2. A posting with no description waits for one (Greenhouse lists carry none).
3. The injection screen reads exactly the text the scorer would read. An unsafe
   posting is never sent to a model (rule 7); the tracker marks it unsafe.
4. Only a screened posting is scored.

If the screen or the model fails, the error propagates and the posting stays
unscored, to be tried again. Nothing here treats a failure as a pass.
"""

from dataclasses import dataclass
from typing import Literal

from shortlist.discovery.models import Posting
from shortlist.llm import LanguageModel
from shortlist.scoring.profile import ScoringProfile
from shortlist.scoring.prompt import screened_text
from shortlist.scoring.score import FitAssessment, score_posting
from shortlist.screening import PromptScreen, ScreenVerdict

Outcome = Literal["excluded", "no_description", "unsafe", "scored"]


@dataclass(frozen=True)
class Assessment:
    outcome: Outcome
    verdict: ScreenVerdict | None = None
    fit: FitAssessment | None = None


def assess_posting(
    posting: Posting,
    company: str,
    profile: ScoringProfile,
    context: str,
    screen: PromptScreen,
    model: LanguageModel,
) -> Assessment:
    """Screen, then score, one posting.

    Raises ``ScreenError``, ``ScoringError`` or ``ModelError``; the posting stays unscored.
    """
    if profile.excludes(company):
        return Assessment("excluded")
    if not posting.description:
        return Assessment("no_description")
    verdict = screen.screen(screened_text(posting, company))
    if not verdict.safe:
        return Assessment("unsafe", verdict)
    fit = score_posting(posting, company, profile, context, model)
    return Assessment("scored", verdict, fit)
