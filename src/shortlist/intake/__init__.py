"""Intake: the scheduled run that turns job boards into stored, scored postings (M2, D37).

``run_daily`` polls each due board with the discovery poller, saves what changed
through a ``PostingStore``, and hands each new or edited posting to a
``Dispatcher``: the scoring queue when deployed, or the screen and scorer at
once. ``handler`` holds the two Lambda entry points. ``dataapi_store`` is the
store on Aurora through the RDS Data API, and ``seed`` loads ``company_boards``
from a boards file (``shortlist seed-boards``). The stacks live in ``infra/``.
"""

from shortlist.intake.daily import BoardReport, RunSummary, is_due, run_daily
from shortlist.intake.dispatch import (
    Dispatcher,
    DispatchError,
    InlineDispatcher,
    QueueDispatcher,
    ScoringJob,
    handle_scoring_records,
)
from shortlist.intake.store import (
    AssessmentRecord,
    BoardRow,
    InMemoryStore,
    ListedPosting,
    PollRecord,
    PostingRow,
    PostingStore,
    posting_id,
)

__all__ = [
    "AssessmentRecord",
    "BoardReport",
    "BoardRow",
    "DispatchError",
    "Dispatcher",
    "InMemoryStore",
    "InlineDispatcher",
    "ListedPosting",
    "PollRecord",
    "PostingRow",
    "PostingStore",
    "QueueDispatcher",
    "RunSummary",
    "ScoringJob",
    "handle_scoring_records",
    "is_due",
    "posting_id",
    "run_daily",
]
