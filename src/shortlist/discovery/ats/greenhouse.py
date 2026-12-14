"""Greenhouse job board API: ``boards-api.greenhouse.io``.

Has ``updated_at``; the list carries no description (fetched per job).
"""

from dataclasses import dataclass
from typing import Any, Literal

from shortlist.discovery.models import Board, Posting, https_url, jobs_list, text_or_none


@dataclass(frozen=True)
class GreenhouseAdapter:
    name: Literal["greenhouse"] = "greenhouse"

    def url(self, token: str) -> str:
        return f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs"

    def parse(self, board: Board, raw: Any) -> list[Posting]:
        return [_posting(board, job) for job in jobs_list(raw)]


def _posting(board: Board, job: dict[str, Any]) -> Posting:
    location = job.get("location")
    return Posting(
        ats="greenhouse",
        board_token=board.token,
        external_id=str(job["id"]),
        title=job["title"],
        location=text_or_none(location.get("name")) if isinstance(location, dict) else None,
        apply_url=https_url(job["absolute_url"]),
        updated_at=job["updated_at"],
        description=None,
    )


GREENHOUSE = GreenhouseAdapter()
