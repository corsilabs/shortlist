"""The monthly spend limit on screening and scoring (D39).

What a call costs, when a posting is refused, and that a refused posting is put back
as pending rather than lost. Fakes only: nothing reaches AWS or spends money. The
companies and postings are fictional.
"""

import math
from datetime import UTC, date, datetime

import pytest

from shortlist.intake import InlineDispatcher, InMemoryStore, QueueDispatcher, run_daily
from shortlist.intake.dispatch import handle_scoring_records
from shortlist.intake.spend import (
    MICROS_PER_USD,
    PROFILE_PRICES,
    RESERVE_MICROS,
    SCREEN_USD_PER_UNIT,
    SpendLimit,
    TokenPrices,
    UnpricedModelError,
    fits,
    limit_micros,
    month_of,
    prices_for,
    reply_micros,
    screen_micros,
)
from shortlist.llm import ModelError, ModelReply, ModelRequest
from shortlist.scoring import MAX_POSTING_CHARACTERS
from test_intake_daily import (
    FIRST,
    LEVER,
    NOW,
    PROFILE,
    Boards,
    FakeQueue,
    FakeScreen,
    Log,
    lever_body,
    ok,
    records,
    reply,
    row,
)

SONNET = "global.anthropic.claude-sonnet-4-6"
LIMIT = SpendLimit.of(35, SONNET)
MONTH = date(2026, 12, 1)


class BilledModel:
    """Answers like the real model, with token counts, or fails without a reply."""

    def __init__(self, log: Log, fail: bool = False) -> None:
        self.log = log
        self.fail = fail

    def complete(self, request: ModelRequest) -> ModelReply:
        self.log.events.append("model")
        if self.fail:
            raise ModelError("the service is unavailable")
        return ModelReply(
            text=reply(84),
            model="claude-sonnet-4-6",
            input_tokens=1_000,
            cached_input_tokens=2_000,
            cache_write_input_tokens=100,
            output_tokens=400,
        )


# Sonnet 4.6, per million tokens: $3 input, $0.30 cache read, $3.75 cache write, $15 output.
REPLY_MICROS = 1_000 * 3 + 2_000 * 0.30 + 100 * 3.75 + 400 * 15


def scorer(
    store: InMemoryStore, *, fail: bool = False, limit: SpendLimit | None = LIMIT
) -> tuple[InlineDispatcher, Log]:
    log = Log()
    dispatcher = InlineDispatcher(
        store,
        FakeScreen(log),
        BilledModel(log, fail),
        PROFILE,
        "context",
        limit=limit,
        clock=lambda: NOW,
    )
    return dispatcher, log


def queued(store: InMemoryStore) -> FakeQueue:
    """Poll the fake Lever board once, with no limit, and return what was queued."""
    queue = FakeQueue()
    run_daily(store, Boards(lever=[ok(lever_body())]), QueueDispatcher(queue, "q", store), NOW)
    return queue


# --- prices --------------------------------------------------------------------------------


def test_a_profile_is_priced_by_its_id_or_its_arn() -> None:
    arn = f"arn:aws:bedrock:us-east-2:111122223333:inference-profile/{SONNET}"
    assert prices_for(SONNET) == prices_for(arn) == PROFILE_PRICES[SONNET]


def test_a_model_with_no_price_is_refused() -> None:
    with pytest.raises(UnpricedModelError, match="claude-opus-5-5"):
        prices_for("global.anthropic.claude-opus-5-5")


def test_every_priced_profile_charges_more_for_output_than_input() -> None:
    for prices in PROFILE_PRICES.values():
        assert prices.cached_input < prices.input < prices.cache_write < prices.output


def test_a_reply_costs_its_tokens_at_each_rate_rounded_up() -> None:
    reply_ = ModelReply("", "m", 1_000, 2_000, 100, 400)
    assert reply_micros(reply_, PROFILE_PRICES[SONNET]) == math.ceil(REPLY_MICROS)
    assert reply_micros(ModelReply("", "m", output_tokens=1), TokenPrices(1, 1, 1, 0.5)) == 1
    assert reply_micros(ModelReply("", "m"), PROFILE_PRICES[SONNET]) == 0


def test_the_screen_is_billed_per_1000_characters_of_each_piece() -> None:
    unit = SCREEN_USD_PER_UNIT * MICROS_PER_USD
    assert screen_micros("x") == math.ceil(unit)
    assert screen_micros("x" * 1_000) == math.ceil(unit)
    assert screen_micros("x" * 1_001) == math.ceil(2 * unit)


def test_the_reserve_covers_the_largest_posting_with_one_repair() -> None:
    sonnet = PROFILE_PRICES[SONNET]
    # About 4 characters a token, plus the uncached instructions; 4,000 output tokens at most.
    worst_call = ModelReply(
        "", "m", input_tokens=MAX_POSTING_CHARACTERS // 4 + 3_000, output_tokens=4_000
    )
    worst = 2 * reply_micros(worst_call, sonnet) + screen_micros("x" * MAX_POSTING_CHARACTERS)
    assert worst <= RESERVE_MICROS


# --- the limit -----------------------------------------------------------------------------


@pytest.mark.parametrize("dollars", [0, -1, math.nan, math.inf])
def test_a_limit_must_be_a_positive_number_of_dollars(dollars: float) -> None:
    with pytest.raises(ValueError, match="positive"):
        limit_micros(dollars)


def test_a_posting_fits_only_with_the_reserve_to_spare() -> None:
    limit = limit_micros(35)
    assert limit == 35 * MICROS_PER_USD
    assert fits(limit - RESERVE_MICROS, limit)
    assert not fits(limit - RESERVE_MICROS + 1, limit)


def test_the_month_is_the_utc_calendar_month() -> None:
    assert month_of(datetime(2026, 12, 31, 23, 59, tzinfo=UTC)) == MONTH
    assert month_of(datetime(2027, 1, 1, 0, 0, tzinfo=UTC)) == date(2027, 1, 1)


# --- the scoring Lambda ----------------------------------------------------------------------


def test_each_scored_posting_adds_what_it_cost_to_the_month() -> None:
    store = InMemoryStore([LEVER])
    dispatcher, _ = scorer(store)
    response, results = handle_scoring_records(records(queued(store)), store, dispatcher)
    assert response == {"batchItemFailures": []}
    assert [r.outcome for r in results] == ["scored", "scored"]
    spent = store.month_spend(MONTH)
    assert spent == dispatcher.usage.spent_micros
    assert spent >= 2 * math.ceil(REPLY_MICROS)


def test_over_the_limit_nothing_is_called_and_the_posting_is_put_back() -> None:
    store = InMemoryStore([LEVER])
    queue = queued(store)
    store.add_spend(MONTH, LIMIT.monthly_micros - RESERVE_MICROS + 1, NOW)
    dispatcher, log = scorer(store)

    response, results = handle_scoring_records(records(queue), store, dispatcher)

    # Not a failure: the message is deleted, and the posting waits as pending instead.
    assert response == {"batchItemFailures": []}
    assert [r.outcome for r in results] == ["over_budget", "over_budget"]
    assert log.events == []
    assert row(store, LEVER, FIRST).pending
    assert row(store, LEVER, FIRST).fit_score is None
    assert store.month_spend(MONTH) == LIMIT.monthly_micros - RESERVE_MICROS + 1


def test_scoring_stops_at_the_limit_within_a_batch() -> None:
    store = InMemoryStore([LEVER])
    queue = queued(store)
    # Room for exactly one more posting.
    store.add_spend(MONTH, LIMIT.monthly_micros - RESERVE_MICROS, NOW)
    dispatcher, log = scorer(store)
    _, results = handle_scoring_records(records(queue), store, dispatcher)
    assert [r.outcome for r in results] == ["scored", "over_budget"]
    assert log.events == ["screen", "model"]


def test_a_failed_model_call_still_records_the_screen_it_paid_for() -> None:
    store = InMemoryStore([LEVER])
    dispatcher, _ = scorer(store, fail=True)
    response, results = handle_scoring_records(records(queued(store)), store, dispatcher)
    assert [r.outcome for r in results] == ["failed", "failed"]
    assert len(response["batchItemFailures"]) == 2
    # The screen was billed; the model returned no reply, so it was not.
    assert 0 < store.month_spend(MONTH) < math.ceil(REPLY_MICROS)


def test_without_a_limit_nothing_is_recorded() -> None:
    store = InMemoryStore([LEVER])
    dispatcher, _ = scorer(store, limit=None)
    handle_scoring_records(records(queued(store)), store, dispatcher)
    assert store.spend == {}
    assert dispatcher.usage.spent_micros == 0


# --- the poll Lambda ------------------------------------------------------------------------


def test_the_poll_queues_nothing_once_the_month_is_spent() -> None:
    store = InMemoryStore([LEVER])
    store.add_spend(MONTH, limit_micros(35), NOW)
    queue = FakeQueue()
    reads: list[date] = []
    month_spend = store.month_spend

    def counted(month: date) -> int:
        reads.append(month)
        return month_spend(month)

    store.month_spend = counted  # type: ignore[method-assign]
    dispatcher = QueueDispatcher(
        queue, "q", store, monthly_limit_micros=limit_micros(35), clock=lambda: NOW
    )
    summary = run_daily(store, Boards(lever=[ok(lever_body())]), dispatcher, NOW)

    assert queue.sent == []
    assert summary.boards[0].postings == {"over_budget": 2}
    assert row(store, LEVER, FIRST).pending
    assert reads == [MONTH]


def test_the_poll_queues_as_before_under_the_limit() -> None:
    store = InMemoryStore([LEVER])
    queue = FakeQueue()
    dispatcher = QueueDispatcher(
        queue, "q", store, monthly_limit_micros=limit_micros(35), clock=lambda: NOW
    )
    summary = run_daily(store, Boards(lever=[ok(lever_body())]), dispatcher, NOW)
    assert summary.boards[0].postings == {"queued": 2}
    assert len(queue.sent) == 2
