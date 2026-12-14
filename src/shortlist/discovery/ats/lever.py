"""Lever postings API: ``api.lever.co``.

No ``updatedAt``, so edits are detected by content hash. robots.txt asks for
one second between requests, which the throttle already keeps.
"""

from dataclasses import dataclass
from typing import Any, Literal

from shortlist.discovery.models import Board, BoardParseError, Posting, https_url, text_or_none


@dataclass(frozen=True)
class LeverAdapter:
    name: Literal["lever"] = "lever"

    def url(self, token: str) -> str:
        return f"https://api.lever.co/v0/postings/{token}?mode=json"

    def parse(self, board: Board, raw: Any) -> list[Posting]:
        if not isinstance(raw, list):
            raise BoardParseError("expected a JSON array of postings")
        return [_posting(board, job) for job in raw]


def _posting(board: Board, job: dict[str, Any]) -> Posting:
    categories = job.get("categories") or {}
    return Posting(
        ats="lever",
        board_token=board.token,
        external_id=job["id"],
        title=job["text"],
        location=text_or_none(categories.get("location")),
        apply_url=https_url(job.get("applyUrl") or job["hostedUrl"]),
        updated_at=None,
        description=text_or_none(job.get("descriptionPlain")),
    )


LEVER = LeverAdapter()
