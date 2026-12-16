"""The monthly spend limit on screening and scoring (D39), and what each call costs.

The scoring Lambda adds what each posting cost to a running total for the calendar
month (UTC) in the database, and checks it before the next posting. Once the total
is within ``RESERVE_MICROS`` of the limit, postings are put back as pending instead
of being scored, and the poll stops queueing until a new month starts. AWS Budgets
cannot do this: it reads billing data hours late (D39).

Prices are US dollars per million tokens through the inference profile named, from
the account's Anthropic offers (``aws bedrock list-foundation-model-agreement-offers``)
on 2026-12-16. Re-check before relying on them (AGENTS.md §5). A profile that is not
listed has no price, and the scorer refuses to run on it: an unpriced model could
spend without limit.

Costs are counted in micro-dollars (millionths of a dollar), integers, so a running
total never drifts.
"""

import math
from dataclasses import dataclass
from datetime import date, datetime

from shortlist.llm import ModelReply
from shortlist.screening import chunks

MICROS_PER_USD = 1_000_000


@dataclass(frozen=True)
class TokenPrices:
    """US dollars per million tokens."""

    input: float
    cached_input: float
    """A cache read."""
    cache_write: float
    """A five-minute cache write, the only kind the requests ask for."""
    output: float


PROFILE_PRICES: dict[str, TokenPrices] = {
    # D38: the scorer until AWS opens the 5.x models to this account.
    "global.anthropic.claude-sonnet-4-6": TokenPrices(3.00, 0.30, 3.75, 15.00),
    "global.anthropic.claude-haiku-4-5-20251001-v1:0": TokenPrices(1.00, 0.10, 1.25, 5.00),
    # D35: the planned scorer.
    "global.anthropic.claude-haiku-5-5": TokenPrices(0.10, 0.01, 0.125, 0.50),
}

SCREEN_USD_PER_UNIT = 0.15 / 1000
"""Bedrock Guardrails content filters: $0.15 per 1,000 text units of up to 1,000 characters."""


class UnpricedModelError(ValueError):
    """The scoring model has no price here, so its spend cannot be limited."""


def prices_for(model_id: str) -> TokenPrices:
    """The prices of an inference profile, given as its ID or its ARN."""
    profile = model_id.rsplit("inference-profile/", 1)[-1]
    try:
        return PROFILE_PRICES[profile]
    except KeyError:
        raise UnpricedModelError(
            f"no price is known for {profile!r}; add it to shortlist.llm.prices first"
        ) from None


def reply_micros(reply: ModelReply, prices: TokenPrices) -> int:
    """What one reply cost, in micro-dollars, rounded up."""
    # Tokens times dollars per million tokens is micro-dollars.
    micros = (
        reply.input_tokens * prices.input
        + reply.cached_input_tokens * prices.cached_input
        + reply.cache_write_input_tokens * prices.cache_write
        + reply.output_tokens * prices.output
    )
    return math.ceil(micros)


def screen_micros(text: str) -> int:
    """What screening ``text`` costs, in micro-dollars: every piece is billed, even on failure."""
    units = sum(math.ceil(len(piece) / 1000) for piece in chunks(text))
    return math.ceil(units * SCREEN_USD_PER_UNIT * MICROS_PER_USD)


RESERVE_MICROS = 250_000
"""$0.25 kept back: the most one posting can cost on Sonnet 4.6.

The scorer reads at most 60,000 characters (about 15,000 tokens) and makes at most two
calls (one repair), each with at most 4,000 output tokens: about 2 x ($0.045 + $0.06),
plus at most 13 screened pieces of 5 units ($0.01). Postings are checked one at a time
in each Lambda and at most two Lambdas run at once (D37), so the limit can be passed by
at most one posting per Lambda.
"""


def month_of(moment: datetime) -> date:
    """The first day of ``moment``'s month in UTC: the key of the running total."""
    return date(moment.year, moment.month, 1)


def limit_micros(monthly_usd: float) -> int:
    """A monthly limit in dollars as micro-dollars. Refuses anything but a positive number."""
    if not math.isfinite(monthly_usd) or monthly_usd <= 0:
        raise ValueError("the monthly spend limit must be a positive number of dollars")
    return round(monthly_usd * MICROS_PER_USD)


def fits(spent_micros: int, monthly_micros: int) -> bool:
    """Whether one more posting fits under the limit, after ``spent_micros`` this month."""
    return spent_micros + RESERVE_MICROS <= monthly_micros


@dataclass(frozen=True)
class SpendLimit:
    """At most ``monthly_micros`` of screening and scoring in a calendar month."""

    monthly_micros: int
    prices: TokenPrices

    @classmethod
    def of(cls, monthly_usd: float, model_id: str) -> "SpendLimit":
        return cls(limit_micros(monthly_usd), prices_for(model_id))

    def allows(self, spent_micros: int) -> bool:
        return fits(spent_micros, self.monthly_micros)
