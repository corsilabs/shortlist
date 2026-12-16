"""How a new or edited posting reaches the screen and the scorer (D37).

The scheduled run hands each posting to a ``Dispatcher``:

- ``QueueDispatcher`` puts it on the scoring queue, one message per posting. This
  is the deployed path: the poll Lambda never calls a model.
- ``InlineDispatcher`` screens and scores it at once and stores the result. The
  scoring Lambda runs it for each queue message (``handle_scoring_records``);
  tests and local runs call it directly.

Either way, a posting counts as dispatched only once its hand-off succeeded, and
only then does the store record its ``dispatched_hash``. Anything that fails stays
pending and is tried again.
"""

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal, Protocol

from pydantic import ValidationError

from shortlist._base import FrozenModel
from shortlist.discovery.models import Posting
from shortlist.intake.spend import SpendLimit, fits, month_of, reply_micros, screen_micros
from shortlist.intake.store import AssessmentRecord, PostingStore
from shortlist.llm import LanguageModel, ModelError, ModelReply, ModelRequest
from shortlist.scoring import Assessment, Outcome, ScoringError, ScoringProfile, assess_posting
from shortlist.screening import PromptScreen, ScreenError, ScreenVerdict

Dispatched = Outcome | Literal["queued", "stale", "over_budget"]
"""What became of a dispatched posting.

- ``stale``: its content changed before it was scored.
- ``over_budget``: the month's spend limit was reached; it was put back as pending (D39).
"""

SQS_MAX_BYTES = 256 * 1024
"""The largest SQS message. Any posting the scorer accepts (60,000 characters at most) fits."""


class ScoringJob(FrozenModel):
    """One posting to screen and score. The body of a scoring-queue message."""

    posting_id: str
    board_id: str
    company: str
    posting: Posting

    @property
    def content_hash(self) -> str:
        return self.posting.content_hash


class DispatchError(Exception):
    """The posting could not be handed on. It stays pending. The message is safe to log."""


@dataclass
class Usage:
    model_calls: int = 0
    screen_calls: int = 0
    spent_micros: int = 0
    """What this run's calls cost, when a spend limit prices them (D39)."""


class Dispatcher(Protocol):
    usage: Usage

    def dispatch(self, job: ScoringJob) -> Dispatched:
        """Hand the posting on, or raise; a raise leaves it pending."""
        ...


@dataclass
class _CountingModel:
    inner: LanguageModel
    usage: Usage
    limit: SpendLimit | None = None
    spent_micros: int = 0

    def complete(self, request: ModelRequest) -> ModelReply:
        self.usage.model_calls += 1
        reply = self.inner.complete(request)
        if self.limit is not None:
            self.spent_micros += reply_micros(reply, self.limit.prices)
        return reply


@dataclass
class _CountingScreen:
    inner: PromptScreen
    usage: Usage
    spent_micros: int = 0

    def screen(self, text: str) -> ScreenVerdict:
        self.usage.screen_calls += 1
        # Counted before the call: every piece is billed, even if the screen then fails.
        self.spent_micros += screen_micros(text)
        return self.inner.screen(text)


@dataclass
class InlineDispatcher:
    """Screen, then score, now; store the result.

    ``context`` is ``scoring_context(profile, sheet)``, built once per run. Calls
    are counted even when they fail, so the run's log shows what was paid for.

    With a ``limit`` (D39), the month's spend is read before each posting. A posting
    that might not fit is put back as pending, never scored; otherwise what its calls
    cost is added to the month's total, even when one of them failed. A model call
    that returned no reply is not billed, so it adds nothing.
    """

    store: PostingStore
    screen: PromptScreen
    model: LanguageModel
    profile: ScoringProfile
    context: str
    usage: Usage = field(default_factory=Usage)
    limit: SpendLimit | None = None
    clock: Callable[[], datetime] = field(default=lambda: datetime.now(UTC))

    def dispatch(self, job: ScoringJob) -> Dispatched:
        month = month_of(self.clock())
        if self.limit is not None and not self.limit.allows(self.store.month_spend(month)):
            self.store.put_back(job.posting_id, job.content_hash)
            return "over_budget"
        screen = _CountingScreen(self.screen, self.usage)
        model = _CountingModel(self.model, self.usage, self.limit)
        try:
            found = assess_posting(
                job.posting, job.company, self.profile, self.context, screen, model
            )
        finally:
            spent = screen.spent_micros + model.spent_micros
            if self.limit is not None and spent:
                self.usage.spent_micros += spent
                self.store.add_spend(month, spent, self.clock())
        stored = self.store.save_assessment(_record(job, found))
        return found.outcome if stored else "stale"


def _record(job: ScoringJob, found: Assessment) -> AssessmentRecord:
    if found.outcome == "unsafe":
        return AssessmentRecord(
            posting_id=job.posting_id, content_hash=job.content_hash, status="unsafe"
        )
    if found.fit is None:
        # Excluded, or no description yet: nothing to score, and nothing to retry until
        # the content changes. An earlier score for older content is cleared.
        return AssessmentRecord(
            posting_id=job.posting_id, content_hash=job.content_hash, status="open"
        )
    fit = found.fit
    return AssessmentRecord(
        posting_id=job.posting_id,
        content_hash=job.content_hash,
        status="open",
        requirements={
            **fit.requirements.model_dump(mode="json"),
            "knockout_questions": list(fit.knockout_questions),
            "lowered_because": list(fit.lowered_because),
        },
        fit_score=fit.score,
        fit_rationale=fit.rationale,
    )


class QueueClient(Protocol):
    """The one SQS call used. In production a ``boto3`` ``sqs`` client."""

    def send_message(self, **kwargs: Any) -> Mapping[str, Any]: ...


@dataclass
class QueueDispatcher:
    """Put the posting on the scoring queue, then record it as dispatched.

    With ``monthly_limit_micros`` (D39), nothing is queued once the month's spend is
    within a posting of the limit: the posting stays pending, and a poll in the next
    month queues it. The month's spend is read once per run.
    """

    client: QueueClient
    queue_url: str
    store: PostingStore
    usage: Usage = field(default_factory=Usage)
    monthly_limit_micros: int | None = None
    clock: Callable[[], datetime] = field(default=lambda: datetime.now(UTC))
    _open: bool | None = field(default=None, init=False)

    def _budget_open(self) -> bool:
        if self.monthly_limit_micros is None:
            return True
        if self._open is None:
            spent = self.store.month_spend(month_of(self.clock()))
            self._open = fits(spent, self.monthly_limit_micros)
        return self._open

    def dispatch(self, job: ScoringJob) -> Dispatched:
        if not self._budget_open():
            return "over_budget"
        body = job.model_dump_json()
        if len(body.encode("utf-8")) > SQS_MAX_BYTES:
            raise DispatchError(f"the posting is over {SQS_MAX_BYTES} bytes as a queue message")
        try:
            self.client.send_message(QueueUrl=self.queue_url, MessageBody=body)
        # The AWS SDK raises its own error classes, which this module does not import.
        except Exception as error:
            refused = f"the queue refused the posting ({type(error).__name__})"
            raise DispatchError(refused) from error
        if not self.store.mark_dispatched(job.posting_id, job.content_hash):
            return "stale"
        return "queued"


@dataclass(frozen=True)
class RecordResult:
    message_id: str
    outcome: Dispatched | Literal["failed"]
    error: str | None = None


def handle_scoring_records(
    records: Sequence[Mapping[str, Any]], store: PostingStore, dispatcher: InlineDispatcher
) -> tuple[dict[str, list[dict[str, str]]], list[RecordResult]]:
    """Score each SQS record; return the Lambda partial-batch response and what happened.

    A message whose posting has changed or gone since it was sent is skipped: a
    newer message carries the new content. Anything that fails is reported back
    to SQS, which delivers it again and, after the queue's last attempt, moves it
    to the dead-letter queue.
    """
    failures: list[dict[str, str]] = []
    results: list[RecordResult] = []
    for record in records:
        message_id = str(record.get("messageId", ""))
        try:
            job = ScoringJob.model_validate(json.loads(record["body"]))
            row = store.get_posting(job.posting_id)
            if row is None or row.content_hash != job.content_hash:
                results.append(RecordResult(message_id, "stale"))
                continue
            results.append(RecordResult(message_id, dispatcher.dispatch(job)))
        except (KeyError, TypeError, json.JSONDecodeError, ValidationError) as error:
            failures.append({"itemIdentifier": message_id})
            bad = f"bad message ({type(error).__name__})"
            results.append(RecordResult(message_id, "failed", bad))
        except Exception as error:
            failures.append({"itemIdentifier": message_id})
            results.append(RecordResult(message_id, "failed", safe_error(error)))
    return {"batchItemFailures": failures}, results


SAFE_MESSAGES: tuple[type[Exception], ...] = (DispatchError, ModelError, ScoringError, ScreenError)
"""Errors whose message is promised never to hold posting text, the profile or a credential."""


def safe_error(error: Exception) -> str:
    """An error for the log: its message only when its class promises it is safe to print."""
    if isinstance(error, SAFE_MESSAGES):
        return f"{type(error).__name__}: {error}"
    return type(error).__name__
