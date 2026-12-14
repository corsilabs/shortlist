"""The shape of the scorer's reply, checked by code before anything uses it.

Every string the model writes came partly from an untrusted posting, so each is
cleaned (printable, single-spaced) and bounded. A reply that breaks a bound is
rejected, not trimmed: a cut-off requirement could say the opposite of the
original.
"""

from typing import Annotated, Literal

from pydantic import AfterValidator, Field, StringConstraints

from shortlist._base import FrozenModel

MAX_ITEMS = 15
MAX_TEXT = 200
MAX_RATIONALE = 600


def _clean(text: str) -> str:
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())


ShortText = Annotated[
    str, AfterValidator(_clean), StringConstraints(min_length=1, max_length=MAX_TEXT)
]
Texts = Annotated[tuple[ShortText, ...], Field(max_length=MAX_ITEMS)]

Seniority = Literal[
    "intern",
    "entry",
    "mid",
    "senior",
    "staff",
    "principal",
    "manager",
    "director",
    "executive",
    "unknown",
]
WorkMode = Literal["onsite", "hybrid", "remote", "unknown"]


class Requirements(FrozenModel):
    """What the posting asks for, as the model read it. Shown to the owner, never trusted."""

    must_have: Texts
    nice_to_have: Texts
    min_years_experience: Annotated[int, Field(ge=0, le=50)] | None
    seniority: Seniority
    work_mode: WorkMode
    locations: Texts
    travel_percent: Annotated[int, Field(ge=0, le=100)] | None
    security_clearance_required: bool
    sponsorship_available: Literal["yes", "no", "unknown"]
    salary_min_usd: Annotated[int, Field(ge=0)] | None
    salary_max_usd: Annotated[int, Field(ge=0)] | None


class FitReply(FrozenModel):
    """The whole reply. Every field is required, so the model cannot leave one out."""

    requirements: Requirements
    knockout_questions: Texts
    """Conditions that reject an applicant on their own, such as a required clearance."""
    deal_breakers_hit: tuple[str, ...]
    """Entries copied exactly from the profile's ``deal_breakers``. Code checks this."""
    must_haves_missing: tuple[str, ...]
    """Entries copied exactly from the profile's ``must_have``. Code checks this."""
    score: Annotated[int, Field(ge=0, le=100)]
    rationale: Annotated[
        str, AfterValidator(_clean), StringConstraints(min_length=1, max_length=MAX_RATIONALE)
    ]
