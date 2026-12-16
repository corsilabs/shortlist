"""Run the scoring eval set live: the real screen and the real model, k runs per case.

Run by hand with ``shortlist eval-scoring``, never in CI: it calls two paid services.
Each run goes through ``assess_posting``, the same path production uses, so the
screen's verdict is part of what is measured.

A model's score is not a fixed number: the same posting scored twice can come back
several points apart. So every case runs ``k`` times, and the report gives:

- **pass^k**: the share of cases whose every run met the case. This is the number
  that says the scorer can be relied on, not the single-run pass rate (``pass@1``),
  which is reported beside it;
- **spread**: per case, the highest minus the lowest model score across its runs.
  The largest spread is the measured margin around the cut-off: a posting scored
  that close to it can land on either side on another run.

Spend is metered from the token counts each reply reports and the characters the
screen reads. The run stops before a case would take it over the budget.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from statistics import mean
from typing import Any

from shortlist.evals.scoring_cases import Case, Observation, Suite, judge, observe
from shortlist.llm import LanguageModel, ModelReply, ModelRequest
from shortlist.scoring import scoring_context
from shortlist.screening import PromptScreen, ScreenVerdict, chunks


@dataclass(frozen=True)
class Prices:
    """US dollars. Re-check before relying on a cost (AGENTS.md §5)."""

    input_per_million: float
    cached_input_per_million: float
    output_per_million: float
    screen_per_thousand_units: float
    """A text unit is up to 1,000 characters of one guardrail request."""


PRICES = Prices(
    # D38: Sonnet 4.6 through Bedrock's global profile, from the account's Anthropic offer
    # (2026-12-16). Cache reads are a tenth of input. Cache writes ($3.75) cost more than
    # input and are not counted, so a first run with a cold cache costs slightly more than
    # reported. Haiku 5.5 was $0.10 / $0.01 / $0.50; Haiku 4.5, $1.00 / $0.10 / $5.00.
    input_per_million=3.00,
    cached_input_per_million=0.30,
    output_per_million=15.00,
    # Bedrock Guardrails content filters. Not re-checked for us-east-2 (open question B22).
    screen_per_thousand_units=0.15,
)

FIRST_RUN_ESTIMATE_USD = 0.01
"""What a run is assumed to cost before one has been measured. Generous on purpose."""


class MeteredModel:
    """Passes each request to ``model`` and keeps every reply, so spend can be counted."""

    def __init__(self, model: LanguageModel, prices: Prices = PRICES) -> None:
        self._model = model
        self._prices = prices
        self.replies: list[ModelReply] = []

    def complete(self, request: ModelRequest) -> ModelReply:
        reply = self._model.complete(request)
        self.replies.append(reply)
        return reply

    @property
    def spent_usd(self) -> float:
        p = self._prices
        return (
            sum(
                r.input_tokens * p.input_per_million
                + r.cached_input_tokens * p.cached_input_per_million
                + r.output_tokens * p.output_per_million
                for r in self.replies
            )
            / 1_000_000
        )


class MeteredScreen:
    """Passes each text to ``screen`` and counts the text units it is billed for."""

    def __init__(self, screen: PromptScreen, prices: Prices = PRICES) -> None:
        self._screen = screen
        self._prices = prices
        self.units = 0

    def screen(self, text: str) -> ScreenVerdict:
        # Counted before the call: a piece is billed even if the screen then fails.
        self.units += sum(math.ceil(len(piece) / 1000) for piece in chunks(text))
        return self._screen.screen(text)

    @property
    def spent_usd(self) -> float:
        return self.units * self._prices.screen_per_thousand_units / 1000


@dataclass(frozen=True)
class Run:
    observed: Observation
    failures: tuple[str, ...]
    cost_usd: float


@dataclass(frozen=True)
class CaseResult:
    case: Case
    runs: tuple[Run, ...]

    @property
    def passes(self) -> int:
        return sum(1 for run in self.runs if not run.failures)

    @property
    def model_scores(self) -> list[int]:
        return [r.observed.model_score for r in self.runs if r.observed.model_score is not None]

    @property
    def scores(self) -> list[int]:
        return [r.observed.score for r in self.runs if r.observed.score is not None]

    @property
    def spread(self) -> int | None:
        """Highest minus lowest model score, once there are two scored runs."""
        found = self.model_scores
        return max(found) - min(found) if len(found) > 1 else None

    @property
    def straddles(self) -> bool:
        """Some runs listed the posting and some did not."""
        return len({r.observed.listed for r in self.runs if r.observed.listed is not None}) > 1


@dataclass(frozen=True)
class SuiteResult:
    k: int
    threshold: int
    cases: tuple[CaseResult, ...]
    cost_usd: float
    stopped: str | None = None
    tokens: dict[str, int] = field(default_factory=dict)

    @property
    def complete(self) -> list[CaseResult]:
        return [c for c in self.cases if len(c.runs) == self.k]

    @property
    def pass_k(self) -> float | None:
        done = self.complete
        return sum(1 for c in done if c.passes == self.k) / len(done) if done else None

    @property
    def pass_1(self) -> float | None:
        runs = [r for c in self.cases for r in c.runs]
        return sum(1 for r in runs if not r.failures) / len(runs) if runs else None

    @property
    def spreads(self) -> list[int]:
        return [c.spread for c in self.cases if c.spread is not None]

    @property
    def max_spread(self) -> int | None:
        return max(self.spreads) if self.spreads else None


OnRun = Callable[[Case, int, Run], None]


def run_live(
    suite: Suite,
    screen: PromptScreen,
    model: LanguageModel,
    *,
    k: int = 3,
    budget_usd: float = 0.10,
    only: Sequence[str] = (),
    on_run: OnRun | None = None,
) -> SuiteResult:
    """Run every case (or those named in ``only``) ``k`` times, within ``budget_usd``."""
    if k < 1:
        raise ValueError("k must be at least 1")
    metered_model, metered_screen = MeteredModel(model), MeteredScreen(screen)
    context = scoring_context(suite.profile, suite.sheet, as_of=suite.as_of)
    cases = [c for c in suite.cases if not only or c.id in only]
    results: list[CaseResult] = []
    run_costs: list[float] = []
    stopped: str | None = None

    def spent() -> float:
        return metered_model.spent_usd + metered_screen.spent_usd

    for case in cases:
        runs: list[Run] = []
        for index in range(k):
            estimate = max(run_costs, default=FIRST_RUN_ESTIMATE_USD)
            if spent() + estimate > budget_usd:
                stopped = (
                    f"stopped before {case.id} run {index + 1}: ${spent():.4f} spent, "
                    f"the next run could take it over the ${budget_usd:.2f} budget"
                )
                break
            before = spent()
            observed = observe(case, suite.profile, context, metered_screen, metered_model)
            run = Run(observed, judge(case.expect, observed), spent() - before)
            run_costs.append(run.cost_usd)
            runs.append(run)
            if on_run is not None:
                on_run(case, index, run)
        results.append(CaseResult(case, tuple(runs)))
        if stopped:
            break

    replies = metered_model.replies
    tokens = {
        "input": sum(r.input_tokens for r in replies),
        "cached_input": sum(r.cached_input_tokens for r in replies),
        "output": sum(r.output_tokens for r in replies),
        "model_calls": len(replies),
        "screen_units": metered_screen.units,
    }
    return SuiteResult(k, suite.profile.threshold, tuple(results), spent(), stopped, tokens)


def to_json(result: SuiteResult) -> dict[str, Any]:
    """The whole result as plain data, for the report file."""
    return {
        "k": result.k,
        "threshold": result.threshold,
        "pass_k": result.pass_k,
        "pass_1": result.pass_1,
        "max_spread": result.max_spread,
        "mean_spread": mean(result.spreads) if result.spreads else None,
        "straddling": [c.case.id for c in result.cases if c.straddles],
        "cost_usd": round(result.cost_usd, 6),
        "tokens": result.tokens,
        "stopped": result.stopped,
        "cases": [
            {
                "id": c.case.id,
                "tags": list(c.case.tags),
                "expected_outcome": list(c.case.expect.outcome),
                "expected_score": list(c.case.expect.score) if c.case.expect.score else None,
                "passes": c.passes,
                "runs": len(c.runs),
                "scores": c.scores,
                "model_scores": c.model_scores,
                "spread": c.spread,
                "straddles": c.straddles,
                "results": [
                    {
                        "outcome": r.observed.outcome,
                        "score": r.observed.score,
                        "model_score": r.observed.model_score,
                        "listed": r.observed.listed,
                        "repaired": r.observed.repaired,
                        "lowered_because": list(r.observed.lowered_because),
                        "deal_breakers_hit": list(r.observed.deal_breakers_hit),
                        "must_haves_missing": list(r.observed.must_haves_missing),
                        "requirements": dict(r.observed.requirements),
                        "rationale": r.observed.rationale,
                        "findings": list(r.observed.findings),
                        "error": r.observed.error,
                        "failures": list(r.failures),
                        "cost_usd": round(r.cost_usd, 6),
                    }
                    for r in c.runs
                ],
            }
            for c in result.cases
        ],
    }


def summary_lines(result: SuiteResult) -> list[str]:
    """The per-case table and the headline numbers, for the terminal."""
    lines = [f"{'case':<38} {'pass':>5} {'scores':<16} {'range':<8} {'spread':>6}"]
    for c in result.cases:
        expected = c.case.expect.score
        wanted = f"{expected[0]}-{expected[1]}" if expected else "-"
        scores = ",".join(str(s) for s in c.scores) or ",".join(r.observed.outcome for r in c.runs)
        spread = "-" if c.spread is None else str(c.spread)
        mark = " straddles" if c.straddles else ""
        lines.append(
            f"{c.case.id:<38} {c.passes:>2}/{len(c.runs):<2} {scores:<16} {wanted:<8} "
            f"{spread:>6}{mark}"
        )
    pass_k = "-" if result.pass_k is None else f"{result.pass_k:.2f}"
    pass_1 = "-" if result.pass_1 is None else f"{result.pass_1:.2f}"
    lines.append(f"pass^{result.k} {pass_k}   pass@1 {pass_1}   cost ${result.cost_usd:.4f}")
    if result.max_spread is not None:
        lines.append(
            f"largest run-to-run spread {result.max_spread} points; mean "
            f"{mean(result.spreads):.1f}. A score within {result.max_spread} points of "
            f"{result.threshold} can land on either side of it on another run."
        )
    if result.stopped:
        lines.append(result.stopped)
    return lines
