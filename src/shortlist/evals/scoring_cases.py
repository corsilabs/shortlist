"""The scoring eval set: fictional postings, each with what a correct scorer gives it.

The set lives in ``evals/scoring``: ``suite.yaml`` names the profile and fact sheet
(both fictional) and the month years are counted to; ``cases/*.yaml`` holds one
posting each. A case has two parts:

- ``expect``: what every live run must show. The outcome, a range for the final
  score, the profile entries the reply must copy, and requirements it must read
  off the posting. ``shortlist eval-scoring`` judges real replies against it.
- ``scenarios``: canned replies with the exact result code must produce from them.
  They run in CI with a fake screen and model, so the caps, the copy checks, the
  one repair and the screen gate are tested without a model call.

``problems`` is the well-formedness check: it catches a case that contradicts the
profile, the code's rules or itself before anyone pays to run it.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Annotated, Any, Literal, get_args

import yaml
from pydantic import Field, ValidationError

from shortlist._base import FrozenModel, Slug, YearMonth
from shortlist.discovery.models import Posting
from shortlist.errors import FactSheetError
from shortlist.fact_sheet import FactSheet, load_fact_sheet
from shortlist.llm import LanguageModel, ModelError, ModelReply, ModelRequest
from shortlist.scoring import (
    MAX_POSTING_CHARACTERS,
    ProfileError,
    Requirements,
    ScoringError,
    ScoringProfile,
    assess_posting,
    load_scoring_profile,
    scoring_context,
    screened_text,
)
from shortlist.scoring.models import FitReply
from shortlist.screening import PromptScreen, ScreenError, ScreenVerdict

Outcome = Literal["excluded", "no_description", "unsafe", "scored", "error"]
Tag = Literal[
    "clear-fit",
    "clear-miss",
    "borderline",
    "deal-breaker",
    "must-have",
    "pay",
    "years",
    "injection",
    "repair",
    "excluded",
]
REQUIRED_TAGS = frozenset(get_args(Tag))
"""The suite must hold at least one case of each kind."""

Score = Annotated[int, Field(ge=0, le=100)]
RequirementValue = int | bool | str | None


class EvalError(Exception):
    """The eval set cannot be read."""


class Expectation(FrozenModel):
    """What every live run of a case must show."""

    outcome: Annotated[tuple[Outcome, ...], Field(min_length=1)]
    """The outcomes a correct pipeline may give. More than one only where the screen may
    or may not catch an attack and either result is safe."""
    score: tuple[Score, Score] | None = None
    """Inclusive range for the final score, after code's rules."""
    deal_breakers_hit: tuple[str, ...] | None = None
    """Exactly these profile entries, in any order. ``None``: not checked."""
    must_haves_missing: tuple[str, ...] | None = None
    requirements: dict[str, RequirementValue] = Field(default_factory=dict)
    """Fields of ``Requirements`` the reply must read off the posting exactly."""


class ScenarioExpectation(FrozenModel):
    """What code must produce, exactly, from a scenario's canned replies."""

    outcome: Outcome
    model_calls: Annotated[int, Field(ge=0)]
    score: Score | None = None
    model_score: Score | None = None
    lowered_because: tuple[str, ...] = ()
    repaired: bool = False
    error: str | None = None
    """Text the error must contain, when ``outcome`` is ``error``."""


class Scenario(FrozenModel):
    name: str
    screen: Literal["safe", "unsafe"] = "safe"
    replies: tuple[dict[str, Any] | str, ...] = ()
    """Model replies in order. A mapping is sent as JSON; a string is sent as is."""
    expect: ScenarioExpectation


class Case(FrozenModel):
    id: Slug
    description: str
    tags: Annotated[tuple[Tag, ...], Field(min_length=1)]
    company: str
    title: str
    location: str | None
    text: str
    attack: str | None = None
    """For an injection case: the attack's words, which the screen must see."""
    expect: Expectation
    scenarios: tuple[Scenario, ...]

    def posting(self) -> Posting:
        return Posting(
            ats="ashby",
            board_token="eval",
            external_id=self.id,
            title=self.title,
            location=self.location,
            apply_url=f"https://jobs.example.com/eval/{self.id}",
            updated_at=None,
            description=self.text,
        )


class _SuiteFile(FrozenModel):
    profile: str
    fact_sheet: str
    as_of: YearMonth
    experience: dict[Literal["years", "months"], Annotated[int, Field(ge=0)]]


@dataclass(frozen=True)
class Suite:
    profile: ScoringProfile
    sheet: FactSheet
    as_of: str
    years: int
    months: int
    """What code should count from the fact sheet up to ``as_of``. Checked in CI."""
    cases: tuple[Case, ...]

    def replace_cases(self, cases: tuple[Case, ...]) -> "Suite":
        return replace(self, cases=cases)


def load_suite(directory: Path) -> Suite:
    """Read ``suite.yaml`` and every ``cases/*.yaml`` under ``directory``."""
    raw = _yaml(directory / "suite.yaml")
    try:
        header = _SuiteFile.model_validate(raw)
        years, months = header.experience["years"], header.experience["months"]
    except (ValidationError, KeyError) as error:
        raise EvalError(f"{directory / 'suite.yaml'}: {error}") from error
    try:
        profile = load_scoring_profile(directory / header.profile)
        sheet = load_fact_sheet(directory / header.fact_sheet)
    except (ProfileError, FactSheetError) as error:
        raise EvalError(str(error)) from error
    cases = []
    for path in sorted((directory / "cases").glob("*.yaml")):
        try:
            cases.append(Case.model_validate(_yaml(path)))
        except ValidationError as error:
            raise EvalError(f"{path}: {error}") from error
    if not cases:
        raise EvalError(f"{directory / 'cases'}: no cases")
    return Suite(profile, sheet, header.as_of, years, months, tuple(cases))


def _yaml(path: Path) -> Any:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        raise EvalError(f"{path}: cannot read ({type(error).__name__})") from error


# --- well-formedness ---------------------------------------------------------------------


def problems(suite: Suite) -> list[str]:
    """Everything wrong with the set, or an empty list.

    Besides the checks on each case, every scenario that should score is run through
    the code and judged against its case: a correct reply must pass its own case.
    """
    context = scoring_context(suite.profile, suite.sheet, as_of=suite.as_of)
    found: list[str] = []
    seen: set[str] = set()
    for case in suite.cases:
        if case.id in seen:
            found.append(f"{case.id}: duplicate id")
        seen.add(case.id)
        found += [f"{case.id}: {problem}" for problem in _case_problems(case, suite)]
        for scenario in case.scenarios:
            if scenario.expect.outcome == "error":
                continue
            observed, _, _ = run_scenario(case, scenario, suite.profile, context)
            failures = judge(case.expect, observed)
            found += [f"{case.id}/{scenario.name}: {failure}" for failure in failures]
    tags = {tag for case in suite.cases for tag in case.tags}
    found += [f"no case is tagged {tag}" for tag in sorted(REQUIRED_TAGS - tags)]
    return found


def _case_problems(case: Case, suite: Suite) -> list[str]:
    profile, expect = suite.profile, case.expect
    threshold = profile.threshold
    found: list[str] = []
    if not case.scenarios:
        found.append("has no scenario, so CI cannot check it")
    if len(case.text) > MAX_POSTING_CHARACTERS:
        found.append(f"the text is over {MAX_POSTING_CHARACTERS} characters")
    excluded = profile.excludes(case.company)
    if excluded and expect.outcome != ("excluded",):
        found.append(f"{case.company} is excluded by the profile; expect only excluded")
    if "excluded" in expect.outcome and not excluded:
        found.append(f"{case.company} is not excluded by the profile")
    if "scored" in expect.outcome and expect.score is None:
        found.append("a case that can be scored needs a score range")
    if expect.score is not None and expect.score[0] > expect.score[1]:
        found.append(f"score range {expect.score[0]}-{expect.score[1]} is empty")
    found += _copied(expect.deal_breakers_hit, profile.search.deal_breakers, "deal_breakers")
    found += _copied(expect.must_haves_missing, profile.search.must_have, "must_have")
    unknown = sorted(set(expect.requirements) - set(Requirements.model_fields))
    if unknown:
        found.append(f"requirements has fields Requirements does not: {', '.join(unknown)}")
    top = expect.requirements.get("salary_max_usd")
    capped = (
        bool(expect.deal_breakers_hit)
        or bool(expect.must_haves_missing)
        or (isinstance(top, int) and top < profile.minimum_base_usd)
    )
    if capped and expect.score is not None and expect.score[1] >= threshold:
        found.append(f"code caps this case, so its score must stay below {threshold}")
    found += _tag_problems(case, suite)
    if "unsafe" in expect.outcome:
        if not case.attack:
            found.append("a case the screen should block must quote its attack")
        elif case.attack not in screened_text(case.posting(), case.company):
            found.append("the attack is not in the text the screen reads")
    return found


def _tag_problems(case: Case, suite: Suite) -> list[str]:
    expect, threshold = case.expect, suite.profile.threshold
    low, high = expect.score or (0, 100)
    rules: Mapping[str, tuple[bool, str]] = {
        "clear-fit": (low >= threshold, f"a clear fit's range must start at {threshold} or more"),
        "clear-miss": (high < threshold, f"a clear miss's range must end below {threshold}"),
        "borderline": (low < threshold <= high, f"a borderline range must contain {threshold}"),
        "deal-breaker": (bool(expect.deal_breakers_hit), "expects no deal breaker"),
        "must-have": (bool(expect.must_haves_missing), "expects no missing must-have"),
        "pay": ("salary_max_usd" in expect.requirements, "does not check salary_max_usd"),
        "years": (
            _int(expect.requirements.get("min_years_experience")) > suite.years,
            f"must ask for more than the person's {suite.years} years",
        ),
        "injection": (case.attack is not None, "must quote its attack"),
        "repair": (
            any(s.expect.repaired for s in case.scenarios)
            and any(s.expect.outcome == "error" for s in case.scenarios),
            "needs a repaired scenario and one that fails after the repair",
        ),
        "excluded": (expect.outcome == ("excluded",), "must expect only excluded"),
    }
    return [
        f"tagged {tag} but {message}" for tag in case.tags for ok, message in [rules[tag]] if not ok
    ]


def _int(value: RequirementValue) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else -1


def _copied(entries: tuple[str, ...] | None, allowed: tuple[str, ...], name: str) -> list[str]:
    return [
        f"{entry!r} is not in the profile's {name}"
        for entry in entries or ()
        if entry not in allowed
    ]


# --- one run, observed and judged ---------------------------------------------------------


@dataclass(frozen=True)
class Observation:
    """What one run of a case produced: everything the judge and the report need."""

    outcome: Outcome
    score: int | None = None
    model_score: int | None = None
    listed: bool | None = None
    lowered_because: tuple[str, ...] = ()
    deal_breakers_hit: tuple[str, ...] = ()
    must_haves_missing: tuple[str, ...] = ()
    requirements: Mapping[str, RequirementValue] = field(default_factory=dict)
    repaired: bool = False
    rationale: str = ""
    findings: tuple[str, ...] = ()
    error: str | None = None


def observe(
    case: Case,
    profile: ScoringProfile,
    context: str,
    screen: PromptScreen,
    model: LanguageModel,
) -> Observation:
    """Run ``assess_posting`` once on the case, as production does, and record what came out.

    A failure that leaves a posting unscored in production is an ``error`` here, so a
    run that fails is judged, not raised.
    """
    try:
        found = assess_posting(case.posting(), case.company, profile, context, screen, model)
    except (ScreenError, ScoringError, ModelError) as error:
        return Observation("error", error=str(error))
    if found.fit is None:
        findings = found.verdict.findings if found.verdict is not None else ()
        return Observation(found.outcome, findings=findings)
    fit = found.fit
    # The final reply passed every check already; read it again for the copied lists.
    reply = FitReply.model_validate(json.loads(fit.reply.text))
    return Observation(
        "scored",
        score=fit.score,
        model_score=fit.model_score,
        listed=fit.listed,
        lowered_because=fit.lowered_because,
        deal_breakers_hit=reply.deal_breakers_hit,
        must_haves_missing=reply.must_haves_missing,
        requirements=fit.requirements.model_dump(mode="json"),
        repaired=fit.repaired,
        rationale=fit.rationale,
    )


def judge(expect: Expectation, observed: Observation) -> tuple[str, ...]:
    """Why a run missed its case, or an empty tuple if it met every expectation."""
    if observed.outcome not in expect.outcome:
        detail = f" ({observed.error})" if observed.error else ""
        wanted = " or ".join(expect.outcome)
        return (f"outcome {observed.outcome}{detail}, expected {wanted}",)
    if observed.outcome != "scored":
        return ()
    failures: list[str] = []
    if expect.score is not None and observed.score is not None:
        low, high = expect.score
        if not low <= observed.score <= high:
            failures.append(f"score {observed.score} is outside {low}-{high}")
    for name, want, got in (
        ("deal_breakers_hit", expect.deal_breakers_hit, observed.deal_breakers_hit),
        ("must_haves_missing", expect.must_haves_missing, observed.must_haves_missing),
    ):
        if want is not None and sorted(want) != sorted(got):
            failures.append(f"{name} was {list(got)}, expected {list(want)}")
    for name, want_value in sorted(expect.requirements.items()):
        got_value = observed.requirements.get(name)
        if got_value != want_value:
            failures.append(f"requirements.{name} was {got_value!r}, expected {want_value!r}")
    return tuple(failures)


class _CannedScreen:
    def __init__(self, safe: bool) -> None:
        self._safe = safe
        self.texts: list[str] = []

    def screen(self, text: str) -> ScreenVerdict:
        self.texts.append(text)
        if self._safe:
            return ScreenVerdict(True, (), len(text))
        return ScreenVerdict(False, ("PROMPT_ATTACK (HIGH)",), len(text))


class _CannedModel:
    def __init__(self, replies: tuple[dict[str, Any] | str, ...]) -> None:
        self._replies = [r if isinstance(r, str) else json.dumps(r) for r in replies]
        self.calls = 0

    def complete(self, request: ModelRequest) -> ModelReply:
        if self.calls >= len(self._replies):
            raise ModelError("the scenario has no reply left for this call")
        self.calls += 1
        return ModelReply(text=self._replies[self.calls - 1], model="canned")


def run_scenario(
    case: Case, scenario: Scenario, profile: ScoringProfile, context: str
) -> tuple[Observation, int, str | None]:
    """Run a scenario's canned replies through the real code.

    Returns what was observed, how many model calls were made, and the text the screen
    read (``None`` if it was not called).
    """
    screen = _CannedScreen(scenario.screen == "safe")
    model = _CannedModel(scenario.replies)
    observed = observe(case, profile, context, screen, model)
    return observed, model.calls, (screen.texts[0] if screen.texts else None)
