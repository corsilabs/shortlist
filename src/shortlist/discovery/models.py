"""Board and posting models shared by every ATS adapter and the poller."""

import hashlib
from typing import Annotated, Any, Literal

from pydantic import StringConstraints

from shortlist._base import FrozenModel
from shortlist.canonical import canonical_json

Ats = Literal["greenhouse", "lever", "ashby"]

# A board token goes into a URL path, so it may hold only characters that cannot
# change the URL's meaning: no slashes, query marks, spaces or dot segments.
BoardToken = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$")]


class BoardParseError(ValueError):
    """A board answered, but not with the payload its ATS documents."""


class Board(FrozenModel):
    """One company's board on one ATS (a row of ``company_boards``)."""

    ats: Ats
    token: BoardToken
    company: str


class Posting(FrozenModel):
    """One open role as the board publishes it.

    ``updated_at`` is set only where the ATS provides it (Greenhouse).
    ``description`` is absent from Greenhouse's list; it is fetched per job
    later, and only for new or edited postings.
    """

    ats: Ats
    board_token: str
    external_id: str
    title: str
    location: str | None
    apply_url: str
    updated_at: str | None
    description: str | None

    @property
    def content_hash(self) -> str:
        """SHA-256 of the canonical JSON: any edit to any field changes it."""
        return hashlib.sha256(canonical_json(self)).hexdigest()


def https_url(url: Any) -> str:
    """The URL, if it is https; anything else is refused."""
    if not isinstance(url, str) or not url.startswith("https://"):
        raise BoardParseError(f"apply URL is not https: {url!r}")
    return url


def text_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def jobs_list(raw: Any, key: str = "jobs") -> list[dict[str, Any]]:
    """The list under ``key`` in a JSON object, or a parse error."""
    if not isinstance(raw, dict) or not isinstance(raw.get(key), list):
        raise BoardParseError(f"expected an object with a '{key}' list")
    jobs: list[dict[str, Any]] = raw[key]
    return jobs
