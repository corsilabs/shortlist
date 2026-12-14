"""Fit scoring: screen a posting, then a small model scores it against the owner's profile.

``assess_posting`` is the entry point. The score decides only whether a posting
appears in the Jobs list; the owner still picks which postings get a draft (D27).
"""

from shortlist.scoring.assess import Assessment, Outcome, assess_posting
from shortlist.scoring.models import FitReply, Requirements
from shortlist.scoring.profile import (
    ProfileError,
    ScoringProfile,
    SearchPreferences,
    load_scoring_profile,
    scoring_profile,
)
from shortlist.scoring.prompt import INSTRUCTIONS, output_schema, scoring_context, screened_text
from shortlist.scoring.score import (
    MAX_POSTING_CHARACTERS,
    FitAssessment,
    ScoringError,
    score_posting,
)

__all__ = [
    "INSTRUCTIONS",
    "MAX_POSTING_CHARACTERS",
    "Assessment",
    "FitAssessment",
    "FitReply",
    "Outcome",
    "ProfileError",
    "Requirements",
    "ScoringError",
    "ScoringProfile",
    "SearchPreferences",
    "assess_posting",
    "load_scoring_profile",
    "output_schema",
    "score_posting",
    "scoring_context",
    "scoring_profile",
    "screened_text",
]
