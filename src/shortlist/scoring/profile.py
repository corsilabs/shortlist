"""The part of the owner's profile that scoring uses, and nothing else.

The profile file also holds attestations (work authorization, sponsorship,
salary answers, demographics). Rule 6 says code fills those, never a model, so
this loader reads only ``search``, the minimum base pay and the fit threshold.
The rest of the file never enters a scoring request.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from pydantic import Field, ValidationError

from shortlist._base import FrozenModel

Remote = Literal["onsite", "hybrid", "remote", "remote_or_hybrid"]
Score = Annotated[int, Field(ge=0, le=100)]


class ProfileError(Exception):
    """The profile file cannot be read or does not have the shape scoring needs."""


class SearchPreferences(FrozenModel):
    role_titles: tuple[str, ...]
    seniority: tuple[str, ...] = ()
    locations: tuple[str, ...] = ()
    remote: Remote = "remote_or_hybrid"
    google_jobs_queries: tuple[str, ...] = ()
    target_companies: tuple[str, ...] = ()
    excluded_companies: tuple[str, ...] = ()
    must_have: tuple[str, ...] = ()
    deal_breakers: tuple[str, ...] = ()


class ScoringProfile(FrozenModel):
    search: SearchPreferences
    minimum_base_usd: Annotated[int, Field(ge=0)] = 0
    threshold: Score = 60
    """Postings scored below this stay out of the Jobs list (decision of 2026-12-09)."""

    def excludes(self, company: str) -> bool:
        wanted = company.casefold().strip()
        return any(wanted == name.casefold().strip() for name in self.search.excluded_companies)


def scoring_profile(raw: Mapping[str, Any]) -> ScoringProfile:
    """Pick the scoring fields out of a parsed profile file."""
    try:
        return ScoringProfile(
            search=raw.get("search") or {},
            minimum_base_usd=(raw.get("compensation") or {}).get("minimum_base_usd") or 0,
            threshold=(raw.get("fit") or {}).get("auto_skip_below", 60),
        )
    except (ValidationError, AttributeError) as error:
        raise ProfileError(f"the profile does not have the shape scoring needs: {error}") from error


def load_scoring_profile(path: Path) -> ScoringProfile:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise ProfileError(f"{path}: cannot read ({type(error).__name__})") from error
    return scoring_profile_from_text(text, source=str(path))


def scoring_profile_from_text(text: str, source: str) -> ScoringProfile:
    """Parse the YAML text of a profile file. ``source`` names it in errors (a path or URI)."""
    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as error:
        raise ProfileError(f"{source}: cannot read ({type(error).__name__})") from error
    if not isinstance(raw, Mapping):
        raise ProfileError(f"{source}: expected a mapping at the top level")
    return scoring_profile(raw)
