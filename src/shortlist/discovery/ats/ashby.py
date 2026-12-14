"""Ashby posting API: ``api.ashbyhq.com``.

Unlisted jobs appear in the payload with ``isListed: false`` and are skipped.
"""

from dataclasses import dataclass
from typing import Any, Literal

from shortlist.discovery.models import Board, Posting, https_url, jobs_list, text_or_none


@dataclass(frozen=True)
class AshbyAdapter:
    name: Literal["ashby"] = "ashby"

    def url(self, token: str) -> str:
        return f"https://api.ashbyhq.com/posting-api/job-board/{token}?includeCompensation=true"

    def parse(self, board: Board, raw: Any) -> list[Posting]:
        return [_posting(board, job) for job in jobs_list(raw) if job.get("isListed")]


def _posting(board: Board, job: dict[str, Any]) -> Posting:
    return Posting(
        ats="ashby",
        board_token=board.token,
        external_id=job["id"],
        title=job["title"],
        location=text_or_none(job.get("location")),
        apply_url=https_url(job.get("applyUrl") or job["jobUrl"]),
        updated_at=None,
        description=text_or_none(job.get("descriptionPlain")),
    )


ASHBY = AshbyAdapter()
