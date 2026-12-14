"""Board identities and parsing each ATS's public payload into postings."""

import hashlib
import json
from typing import Annotated, Any, Literal

from pydantic import StringConstraints

from shortlist._base import FrozenModel
from shortlist.rendering.canonical import canonical_json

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


def board_url(board: Board) -> str:
    match board.ats:
        case "greenhouse":
            return f"https://boards-api.greenhouse.io/v1/boards/{board.token}/jobs"
        case "lever":
            return f"https://api.lever.co/v0/postings/{board.token}?mode=json"
        case "ashby":
            return (
                f"https://api.ashbyhq.com/posting-api/job-board/{board.token}"
                "?includeCompensation=true"
            )


def parse_board(board: Board, body: bytes) -> list[Posting]:
    """Every listed posting on the board, in the board's order.

    Raises ``BoardParseError`` for a payload that is not the documented shape,
    so a maintenance page or an empty error body never looks like a board
    whose jobs all disappeared.
    """
    try:
        raw = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise BoardParseError(f"{board.ats}/{board.token}: body is not JSON") from error
    try:
        match board.ats:
            case "greenhouse":
                return [_greenhouse(board, job) for job in _list(raw, "jobs")]
            case "lever":
                if not isinstance(raw, list):
                    raise BoardParseError("expected a JSON array of postings")
                return [_lever(board, job) for job in raw]
            case "ashby":
                return [_ashby(board, job) for job in _list(raw, "jobs") if job.get("isListed")]
    except (KeyError, TypeError, AttributeError) as error:
        raise BoardParseError(f"{board.ats}/{board.token}: missing field {error}") from error


def _list(raw: Any, key: str) -> list[dict[str, Any]]:
    if not isinstance(raw, dict) or not isinstance(raw.get(key), list):
        raise BoardParseError(f"expected an object with a '{key}' list")
    jobs: list[dict[str, Any]] = raw[key]
    return jobs


def _https(url: Any) -> str:
    if not isinstance(url, str) or not url.startswith("https://"):
        raise BoardParseError(f"apply URL is not https: {url!r}")
    return url


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _greenhouse(board: Board, job: dict[str, Any]) -> Posting:
    location = job.get("location")
    return Posting(
        ats="greenhouse",
        board_token=board.token,
        external_id=str(job["id"]),
        title=job["title"],
        location=_text(location.get("name")) if isinstance(location, dict) else None,
        apply_url=_https(job["absolute_url"]),
        updated_at=job["updated_at"],
        description=None,
    )


def _lever(board: Board, job: dict[str, Any]) -> Posting:
    categories = job.get("categories") or {}
    return Posting(
        ats="lever",
        board_token=board.token,
        external_id=job["id"],
        title=job["text"],
        location=_text(categories.get("location")),
        apply_url=_https(job.get("applyUrl") or job["hostedUrl"]),
        updated_at=None,
        description=_text(job.get("descriptionPlain")),
    )


def _ashby(board: Board, job: dict[str, Any]) -> Posting:
    return Posting(
        ats="ashby",
        board_token=board.token,
        external_id=job["id"],
        title=job["title"],
        location=_text(job.get("location")),
        apply_url=_https(job.get("applyUrl") or job["jobUrl"]),
        updated_at=None,
        description=_text(job.get("descriptionPlain")),
    )
