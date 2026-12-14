"""The ``score`` command, end to end, with the board, the screen and the model faked."""

import json
from pathlib import Path
from typing import Any

import pytest

import shortlist.cli as cli
from shortlist.discovery.http import FetchError, FetchResult
from shortlist.llm import ModelReply, ModelRequest
from shortlist.screening import ScreenError, ScreenVerdict

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "boards"
REPO_ROOT = Path(__file__).resolve().parent.parent

REPLY = json.dumps(
    {
        "requirements": {
            "must_have": ["Python"],
            "nice_to_have": [],
            "min_years_experience": None,
            "seniority": "senior",
            "work_mode": "remote",
            "locations": [],
            "travel_percent": None,
            "security_clearance_required": False,
            "sponsorship_available": "unknown",
            "salary_min_usd": None,
            "salary_max_usd": None,
        },
        "knockout_questions": [],
        "deal_breakers_hit": [],
        "must_haves_missing": [],
        "score": 77,
        "rationale": "Good match.",
    }
)


class Model:
    def __init__(self) -> None:
        self.requests: list[ModelRequest] = []

    def complete(self, request: ModelRequest) -> ModelReply:
        self.requests.append(request)
        return ModelReply(text=REPLY, model="fake-haiku", input_tokens=900, output_tokens=120)


class Screen:
    def __init__(self, verdict: ScreenVerdict | Exception) -> None:
        self.verdict = verdict

    def screen(self, text: str) -> ScreenVerdict:
        if isinstance(self.verdict, Exception):
            raise self.verdict
        return self.verdict


def _run(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    screen: Any,
    fetched: FetchResult | Exception | None = None,
    extra: tuple[str, ...] = (),
) -> tuple[int, Model, Path]:
    model = Model()
    body = (FIXTURES / "ashby.json").read_bytes()

    def fetch(board: Any) -> FetchResult:
        if isinstance(fetched, Exception):
            raise fetched
        return fetched or FetchResult(200, None, body)

    monkeypatch.setattr(cli, "fetch_board", fetch)
    monkeypatch.setattr(cli, "guardrail_screen", lambda gid, version: screen)
    monkeypatch.setattr(cli, "scoring_model", lambda: model)
    out = tmp_path / "scores.json"
    code = cli.main(
        [
            "score",
            *("--ats", "ashby", "--board", "fabrikam", "--company", "Fabrikam AI"),
            *("--profile", str(REPO_ROOT / "data" / "profile.example.yaml")),
            *("--fact-sheet", str(REPO_ROOT / "data" / "fact_sheet.example.yaml")),
            *("--guardrail-id", "gr-1", "--guardrail-version", "1", "--out", str(out)),
            *extra,
        ]
    )
    return code, model, out


def test_a_safe_posting_is_scored_and_written(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, model, out = _run(monkeypatch, tmp_path, screen=Screen(ScreenVerdict(True)))

    assert code == 0
    (row,) = json.loads(out.read_text(encoding="utf-8"))
    assert row["outcome"] == "scored"
    assert (row["score"], row["listed"], row["model"]) == (77, True, "fake-haiku")
    assert row["tokens"] == {"input": 900, "cached_input": 0, "output": 120}
    assert len(model.requests) == 1
    assert "1 postings on the board; scoring 1" in capsys.readouterr().out


def test_an_unsafe_posting_is_recorded_and_not_scored(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    verdict = ScreenVerdict(False, ("PROMPT_ATTACK (HIGH)",))

    code, model, out = _run(monkeypatch, tmp_path, screen=Screen(verdict))

    assert code == 0
    (row,) = json.loads(out.read_text(encoding="utf-8"))
    assert (row["outcome"], row["findings"]) == ("unsafe", ["PROMPT_ATTACK (HIGH)"])
    assert model.requests == []


def test_a_failed_screen_is_an_error_row_and_a_failing_exit(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    code, model, out = _run(monkeypatch, tmp_path, screen=Screen(ScreenError("no verdict")))

    assert code == 1
    (row,) = json.loads(out.read_text(encoding="utf-8"))
    assert (row["outcome"], row["error"]) == ("error", "no verdict")
    assert model.requests == []


def test_the_title_filter_and_limit_cap_what_is_spent(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    screen = Screen(ScreenVerdict(True))

    code, model, out = _run(monkeypatch, tmp_path, screen=screen, extra=("--title", "designer"))

    assert code == 0
    assert json.loads(out.read_text(encoding="utf-8")) == []
    assert model.requests == []


@pytest.mark.parametrize(
    "fetched", [FetchResult(404, None, b""), FetchError("timed out"), FetchResult(200, None, b"[")]
)
def test_a_board_that_cannot_be_read_fails_before_any_spend(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, fetched: Any
) -> None:
    code, model, out = _run(
        monkeypatch, tmp_path, screen=Screen(ScreenVerdict(True)), fetched=fetched
    )

    assert code == 1
    assert model.requests == []
    assert not out.exists()


def test_the_real_screen_factory_builds_a_guardrails_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")

    screen = cli.guardrail_screen("gr-1", "2")

    assert screen.guardrail_id == "gr-1"  # type: ignore[attr-defined]
    assert screen.version == "2"  # type: ignore[attr-defined]
    assert screen.client.meta.region_name == "us-east-2"  # type: ignore[attr-defined]
