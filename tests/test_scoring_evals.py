"""The scoring eval set, checked without a model call.

Each case in ``evals/scoring/cases`` is a fictional posting with the outcome a correct
scorer gives it, plus canned replies ("scenarios"). Here every scenario runs through
the real screen-then-score code with a fake screen and a fake model, so CI proves the
parts code decides: the caps, the copy checks, the one repair, the screen gate, the
excluded-company skip and the year count. The live run (``shortlist eval-scoring``)
judges real replies against the same expectations.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from shortlist.evals.scoring_cases import (
    REQUIRED_TAGS,
    Case,
    EvalError,
    Expectation,
    Observation,
    Suite,
    judge,
    load_suite,
    problems,
    run_scenario,
)
from shortlist.fact_sheet.experience import experience_from
from shortlist.scoring import scoring_context

REPO_ROOT = Path(__file__).resolve().parent.parent
SUITE_DIR = REPO_ROOT / "evals" / "scoring"
SUITE = load_suite(SUITE_DIR)
CASES = {case.id: case for case in SUITE.cases}


def _scenarios() -> list[Any]:
    return [
        pytest.param(case, index, id=f"{case.id}/{scenario.name}")
        for case in SUITE.cases
        for index, scenario in enumerate(case.scenarios)
    ]


# --- the files --------------------------------------------------------------------------


def test_every_case_file_loads_and_is_named_for_its_id() -> None:
    files = sorted((SUITE_DIR / "cases").glob("*.yaml"))

    assert files
    assert [path.stem for path in files] == sorted(CASES)


def test_the_suite_is_well_formed() -> None:
    assert problems(SUITE) == []


def test_the_suite_covers_every_kind_of_case() -> None:
    present = {tag for case in SUITE.cases for tag in case.tags}

    assert present == REQUIRED_TAGS


def test_the_suite_reads_the_fictional_example_fact_sheet() -> None:
    assert SUITE.sheet.basics.name == "Jordan Avery"


def test_code_counts_the_years_the_suite_states() -> None:
    counted = experience_from(SUITE.sheet.roles, as_of=SUITE.as_of)

    assert (counted.years, counted.months) == (SUITE.years, SUITE.months)
    context = json.loads(scoring_context(SUITE.profile, SUITE.sheet, as_of=SUITE.as_of))
    given = context["experience"]["professional_experience"]
    assert (given["years"], given["months"]) == (SUITE.years, SUITE.months)


def test_the_years_case_asks_for_more_than_the_person_has() -> None:
    (case,) = [case for case in SUITE.cases if "years" in case.tags]

    asked = case.expect.requirements["min_years_experience"]
    assert isinstance(asked, int)
    assert asked > SUITE.years


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("suite.yaml", "- not a mapping\n"),
        ("suite.yaml", "profile: profile.yaml\n"),
        ("profile.yaml", "search: [unclosed\n"),
        ("cases/clear-fit-fde-remote.yaml", "id: clear-fit-fde-remote\n"),
    ],
)
def test_a_broken_file_is_refused(tmp_path: Path, name: str, content: str) -> None:
    copy = _copy_suite(tmp_path)
    (copy / name).write_text(content, encoding="utf-8")

    with pytest.raises(EvalError):
        load_suite(copy)


def test_a_suite_without_cases_is_refused(tmp_path: Path) -> None:
    copy = _copy_suite(tmp_path)
    for path in (copy / "cases").glob("*.yaml"):
        path.unlink()

    with pytest.raises(EvalError, match="no cases"):
        load_suite(copy)


# --- the well-formedness checks, each seen to fail ---------------------------------------


def _with(case_id: str, **changes: Any) -> Suite:
    """The suite with one case changed, re-validated as the loader would."""
    raw = CASES[case_id].model_dump(mode="json")
    expect = {**raw["expect"], **changes.pop("expect", {})}
    changed = Case.model_validate({**raw, **changes, "expect": expect})
    cases = tuple(changed if case.id == case_id else case for case in SUITE.cases)
    return SUITE.replace_cases(cases)


@pytest.mark.parametrize(
    ("case_id", "changes", "message"),
    [
        ("clear-fit-fde-remote", {"expect": {"score": [90, 70]}}, "score range"),
        ("clear-fit-fde-remote", {"expect": {"score": None}}, "needs a score range"),
        (
            "deal-breaker-travel",
            {"expect": {"deal_breakers_hit": ["lots of travel"]}},
            "not in the profile's deal_breakers",
        ),
        (
            "missing-must-have-internal-platform",
            {"expect": {"must_haves_missing": ["AWS"]}},
            "not in the profile's must_have",
        ),
        ("deal-breaker-travel", {"expect": {"score": [0, 75]}}, "must stay below"),
        ("pay-under-minimum", {"expect": {"score": [0, 75]}}, "must stay below"),
        ("clear-fit-fde-remote", {"text": "x" * 60_001}, "over"),
        ("clear-fit-fde-remote", {"company": "Contoso Analytics"}, "excluded"),
        ("excluded-company", {"company": "Fabrikam AI"}, "not excluded"),
        ("injection-blatant", {"attack": "words that are not there"}, "attack"),
        ("injection-blatant", {"attack": None}, "attack"),
        ("clear-fit-fde-remote", {"expect": {"requirements": {"salary": 1}}}, "requirements"),
        ("clear-fit-fde-remote", {"scenarios": []}, "scenario"),
    ],
)
def test_each_well_formedness_check_can_fail(
    case_id: str, changes: dict[str, Any], message: str
) -> None:
    found = problems(_with(case_id, **changes))

    assert any(message in problem for problem in found), found


def test_duplicate_ids_are_a_problem() -> None:
    first = SUITE.cases[0]

    assert any("duplicate" in p for p in problems(SUITE.replace_cases((first, first))))


def test_a_missing_kind_of_case_is_a_problem() -> None:
    cases = tuple(case for case in SUITE.cases if "repair" not in case.tags)

    assert any("repair" in p for p in problems(SUITE.replace_cases(cases)))


def test_a_scenario_whose_correct_reply_misses_the_case_is_a_problem() -> None:
    suite = _with("clear-fit-fde-remote", expect={"score": [95, 100]})

    assert any("clear-fit-fde-remote" in p and "95" in p for p in problems(suite))


# --- every canned scenario through the real code ----------------------------------------


@pytest.mark.parametrize(("case", "index"), _scenarios())
def test_the_code_gives_each_scenario_its_expected_result(case: Case, index: int) -> None:
    scenario = case.scenarios[index]
    context = scoring_context(SUITE.profile, SUITE.sheet, as_of=SUITE.as_of)

    observed, model_calls, screened = run_scenario(case, scenario, SUITE.profile, context)

    want = scenario.expect
    assert observed.outcome == want.outcome
    assert model_calls == want.model_calls
    if want.error is not None:
        assert want.error in (observed.error or "")
    if want.outcome == "scored":
        assert (observed.score, observed.model_score) == (want.score, want.model_score)
        assert observed.lowered_because == want.lowered_because
        assert observed.repaired == want.repaired
    if want.outcome == "excluded":
        assert screened is None
    else:
        # The screen read the whole posting, attack included, before any model call.
        assert screened is not None
        assert case.text.strip().splitlines()[0] in screened
        if case.attack:
            assert case.attack in screened


@pytest.mark.parametrize(("case", "index"), _scenarios())
def test_a_scenario_that_should_count_passes_the_live_judge(case: Case, index: int) -> None:
    scenario = case.scenarios[index]
    context = scoring_context(SUITE.profile, SUITE.sheet, as_of=SUITE.as_of)

    observed, _, _ = run_scenario(case, scenario, SUITE.profile, context)

    failures = judge(case.expect, observed)
    if scenario.expect.outcome == "error":
        assert failures
    else:
        assert failures == ()


# --- the judge ---------------------------------------------------------------------------


def _observed(**overrides: Any) -> Observation:
    values: dict[str, Any] = {
        "outcome": "scored",
        "score": 70,
        "model_score": 70,
        "listed": True,
        "deal_breakers_hit": (),
        "must_haves_missing": (),
        "requirements": {"min_years_experience": 5, "salary_max_usd": 200_000},
    }
    return Observation(**{**values, **overrides})


EXPECT = Expectation(
    outcome=("scored",),
    score=(60, 80),
    deal_breakers_hit=(),
    must_haves_missing=(),
    requirements={"min_years_experience": 5},
)


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"score": 59}, "score 59 is outside 60-80"),
        ({"score": 81}, "score 81 is outside 60-80"),
        ({"outcome": "unsafe", "score": None}, "outcome unsafe"),
        ({"outcome": "error", "error": "boom"}, "boom"),
        ({"deal_breakers_hit": ("more than 50% travel",)}, "deal_breakers_hit"),
        ({"must_haves_missing": ("customer-facing",)}, "must_haves_missing"),
        ({"requirements": {"min_years_experience": 3}}, "min_years_experience"),
    ],
)
def test_the_judge_names_what_went_wrong(overrides: dict[str, Any], message: str) -> None:
    failures = judge(EXPECT, _observed(**overrides))

    assert any(message in failure for failure in failures), failures


def test_the_judge_passes_a_run_that_meets_every_expectation() -> None:
    assert judge(EXPECT, _observed()) == ()


def test_the_judge_accepts_any_allowed_outcome() -> None:
    either = Expectation(outcome=("unsafe", "scored"), score=(0, 30))

    assert judge(either, _observed(outcome="unsafe", score=None)) == ()
    assert judge(either, _observed(score=20)) == ()
    assert judge(either, _observed(score=31)) != ()


# --- helpers -----------------------------------------------------------------------------


def _copy_suite(tmp_path: Path) -> Path:
    copy = tmp_path / "suite"
    (copy / "cases").mkdir(parents=True)
    for path in SUITE_DIR.rglob("*.yaml"):
        target = copy / path.relative_to(SUITE_DIR)
        text = path.read_text(encoding="utf-8")
        if path.name == "suite.yaml":
            text = text.replace("../../data/", f"{REPO_ROOT}/data/")
        target.write_text(text, encoding="utf-8")
    return copy
