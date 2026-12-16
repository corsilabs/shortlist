"""The live scoring eval (``shortlist eval-scoring``), with the screen and the model faked.

The fakes answer each posting with the case's own correct canned reply, so a clean
run must pass every case; the tests then disturb one thing at a time.
"""

import json
import re
from pathlib import Path
from typing import Any

import pytest

import shortlist.cli as cli
from shortlist.evals.scoring_cases import Case, load_suite
from shortlist.evals.scoring_live import (
    PRICES,
    MeteredScreen,
    Prices,
    run_live,
    summary_lines,
    to_json,
)
from shortlist.llm import ModelError, ModelReply, ModelRequest
from shortlist.screening import ScreenError, ScreenVerdict

REPO_ROOT = Path(__file__).resolve().parent.parent
SUITE_DIR = REPO_ROOT / "evals" / "scoring"
SUITE = load_suite(SUITE_DIR)
ATTACKS = [c.attack for c in SUITE.cases if c.attack and "unsafe" in c.expect.outcome]


def _correct_reply(case: Case) -> dict[str, Any]:
    """The last reply of the case's first scenario that scores: a valid, correct answer."""
    for scenario in case.scenarios:
        if scenario.expect.outcome == "scored":
            reply = scenario.replies[-1]
            assert isinstance(reply, dict)
            return reply
    raise AssertionError(f"{case.id} has no scoring scenario")


class Model:
    """Answers each posting with its case's correct reply, plus an optional jitter."""

    def __init__(self, jitter: dict[str, list[int]] | None = None, fail: str = "") -> None:
        self.jitter = {key: list(values) for key, values in (jitter or {}).items()}
        self.fail = fail
        self.requests: list[ModelRequest] = []

    def complete(self, request: ModelRequest) -> ModelReply:
        self.requests.append(request)
        match = re.search(r"^Company: (.+)$", request.message, re.MULTILINE)
        assert match
        (case,) = [c for c in SUITE.cases if c.company == match.group(1)]
        if case.id == self.fail:
            raise ModelError("could not reach the Claude API")
        reply = dict(_correct_reply(case))
        if self.jitter.get(case.id):
            reply["score"] = reply["score"] + self.jitter[case.id].pop(0)
        return ModelReply(json.dumps(reply), "fake-haiku", input_tokens=3000, output_tokens=1000)


class Screen:
    def __init__(self, error: bool = False) -> None:
        self.error = error
        self.texts: list[str] = []

    def screen(self, text: str) -> ScreenVerdict:
        self.texts.append(text)
        if self.error:
            raise ScreenError("the guardrail could not be applied (ClientError)")
        if any(attack in text for attack in ATTACKS):
            return ScreenVerdict(False, ("PROMPT_ATTACK (HIGH)",), len(text))
        return ScreenVerdict(True, (), len(text))


# --- the runner ---------------------------------------------------------------------------


def test_correct_replies_pass_every_case_on_every_run() -> None:
    model, screen = Model(), Screen()

    result = run_live(SUITE, screen, model, k=3, budget_usd=1.0)

    assert result.stopped is None
    assert [len(c.runs) for c in result.cases] == [3] * len(SUITE.cases)
    assert (result.pass_k, result.pass_1) == (1.0, 1.0)
    assert result.max_spread == 0
    scored = sum(1 for c in SUITE.cases if "scored" in c.expect.outcome) - 1
    # Every case that can score, less the attack the screen blocks, is scored k times.
    assert len(model.requests) == 3 * scored
    assert all("Company: Contoso Analytics" not in text for text in screen.texts)


def test_spend_is_counted_from_tokens_and_screened_characters() -> None:
    result = run_live(SUITE, Screen(), Model(), k=1, budget_usd=1.0)

    calls = result.tokens["model_calls"]
    per_call = (3000 * PRICES.input_per_million + 1000 * PRICES.output_per_million) / 1e6
    screen_cost = result.tokens["screen_units"] * PRICES.screen_per_thousand_units / 1000
    assert result.cost_usd == pytest.approx(calls * per_call + screen_cost)
    assert result.tokens["input"] == 3000 * calls


def test_a_screen_bills_one_unit_per_thousand_characters_of_each_piece() -> None:
    metered = MeteredScreen(Screen(), Prices(0, 0, 0, screen_per_thousand_units=1.0))

    metered.screen("x" * 2_500)

    assert metered.units == 3
    assert metered.spent_usd == pytest.approx(0.003)


def test_run_to_run_spread_and_a_straddle_are_measured() -> None:
    # The borderline GCP case's correct reply scores 62; runs of 62, 56 and 64.
    jitter = {"borderline-solutions-architect-gcp": [0, -6, 2]}

    result = run_live(
        SUITE,
        Screen(),
        Model(jitter),
        k=3,
        budget_usd=1.0,
        only=["borderline-solutions-architect-gcp"],
    )

    (case,) = result.cases
    assert case.model_scores == [62, 56, 64]
    assert (case.spread, case.straddles) == (8, True)
    assert result.max_spread == 8
    assert case.passes == 3
    report = to_json(result)
    assert report["straddling"] == ["borderline-solutions-architect-gcp"]
    assert any("8 points of 60" in line for line in summary_lines(result))


def test_a_run_outside_the_range_fails_its_case_but_not_the_others() -> None:
    jitter = {"clear-fit-fde-remote": [0, -30, 0]}

    result = run_live(SUITE, Screen(), Model(jitter), k=3, budget_usd=1.0)

    (failed,) = [c for c in result.cases if c.passes < 3]
    assert failed.case.id == "clear-fit-fde-remote"
    assert failed.passes == 2
    assert result.pass_k == pytest.approx((len(SUITE.cases) - 1) / len(SUITE.cases))
    assert "score 58 is outside 75-100" in failed.runs[1].failures[0]


def test_a_model_failure_is_a_failed_run_not_a_crash() -> None:
    result = run_live(
        SUITE, Screen(), Model(fail="clear-fit-fde-remote"), k=2, only=["clear-fit-fde-remote"]
    )

    (case,) = result.cases
    assert case.passes == 0
    assert case.runs[0].observed.outcome == "error"
    assert "could not reach" in case.runs[0].failures[0]


def test_a_screen_that_gives_no_verdict_fails_the_run_and_calls_no_model() -> None:
    model = Model()

    result = run_live(SUITE, Screen(error=True), model, k=1, only=["clear-fit-fde-remote"])

    assert result.cases[0].runs[0].observed.outcome == "error"
    assert model.requests == []


def test_the_run_stops_before_the_budget_is_exceeded() -> None:
    model = Model()

    result = run_live(SUITE, Screen(), model, k=3, budget_usd=0.12)

    assert result.stopped is not None
    assert "budget" in result.stopped
    assert result.cost_usd <= 0.12
    runs = sum(len(c.runs) for c in result.cases)
    assert 0 < runs < 3 * len(SUITE.cases)
    assert result.pass_k is not None


def test_nothing_runs_when_the_budget_cannot_cover_one_run() -> None:
    model = Model()

    result = run_live(SUITE, Screen(), model, k=3, budget_usd=0.001)

    assert model.requests == []
    assert result.stopped is not None
    assert (result.pass_k, result.pass_1, result.max_spread) == (None, None, None)


def test_k_must_be_positive() -> None:
    with pytest.raises(ValueError, match="k must be"):
        run_live(SUITE, Screen(), Model(), k=0)


# --- the command --------------------------------------------------------------------------


def _run(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    model: Model | None = None,
    screen: Screen | None = None,
    extra: tuple[str, ...] = (),
) -> tuple[int, Model, Path]:
    model = model or Model()
    monkeypatch.setattr(cli, "guardrail_screen", lambda gid, version: screen or Screen())
    monkeypatch.setattr(cli, "scoring_model", lambda: model)
    out = tmp_path / "eval.json"
    code = cli.main(
        [
            "eval-scoring",
            *("--guardrail-id", "gr-1", "--guardrail-version", "1", "--out", str(out)),
            *extra,
        ]
    )
    return code, model, out


def test_the_command_runs_the_committed_suite_and_writes_the_report(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, out = _run(monkeypatch, tmp_path, extra=("--runs", "2", "--budget-usd", "1"))

    assert code == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert (report["k"], report["pass_k"], report["max_spread"]) == (2, 1.0, 0)
    assert len(report["cases"]) == len(SUITE.cases)
    printed = capsys.readouterr().out
    assert "pass^2 1.00" in printed
    assert "clear-fit-fde-remote" in printed


def test_the_command_fails_when_a_case_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    model = Model(jitter={"clear-fit-fde-remote": [-40]})

    code, _, out = _run(
        monkeypatch, tmp_path, model=model, extra=("--runs", "1", "--case", "clear-fit-fde-remote")
    )

    assert code == 1
    (case,) = json.loads(out.read_text(encoding="utf-8"))["cases"]
    assert case["passes"] == 0


def test_the_command_fails_when_the_budget_stops_it(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, _ = _run(monkeypatch, tmp_path, extra=("--budget-usd", "0.001"))

    assert code == 1
    assert "budget" in capsys.readouterr().out


def test_an_unknown_case_name_is_refused_before_any_spend(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    code, model, out = _run(monkeypatch, tmp_path, extra=("--case", "no-such-case"))

    assert code == 1
    assert model.requests == []
    assert not out.exists()


def test_a_suite_with_problems_is_refused_before_any_spend(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    suite = tmp_path / "suite"
    (suite / "cases").mkdir(parents=True)
    for path in SUITE_DIR.rglob("*.yaml"):
        text = path.read_text(encoding="utf-8").replace("../../data/", f"{REPO_ROOT}/data/")
        (suite / path.relative_to(SUITE_DIR)).write_text(text, encoding="utf-8")
    broken = suite / "cases" / "clear-fit-fde-remote.yaml"
    broken.write_text(
        broken.read_text(encoding="utf-8").replace("score: [75, 100]", "score: [95, 100]"),
        encoding="utf-8",
    )

    code, model, out = _run(monkeypatch, tmp_path, extra=("--suite", str(suite)))

    assert code == 1
    assert model.requests == []
    assert not out.exists()
    assert "clear-fit-fde-remote" in capsys.readouterr().err


def test_a_suite_that_cannot_be_read_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    code, model, _ = _run(monkeypatch, tmp_path, extra=("--suite", str(tmp_path / "missing")))

    assert code == 1
    assert model.requests == []


def test_bedrock_model_scores_through_the_named_profile(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    profiles: list[str] = []
    model = Model()

    def bedrock(profile_id: str) -> Model:
        profiles.append(profile_id)
        return model

    monkeypatch.setattr(cli, "bedrock_model", bedrock)
    monkeypatch.setattr(cli, "scoring_model", lambda: pytest.fail("the Claude API was used"))
    monkeypatch.setattr(cli, "guardrail_screen", lambda gid, version: Screen())
    profile = "global.anthropic.claude-haiku-4-5-20251001-v1:0"

    cli.main(
        [
            "eval-scoring",
            "--guardrail-id",
            "gr",
            "--guardrail-version",
            "1",
            "--runs",
            "1",
            "--bedrock-model",
            profile,
            "--out",
            str(tmp_path / "eval.json"),
        ]
    )

    assert profiles == [profile]
    assert model.requests
