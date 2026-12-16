"""The Lambda entry points: wiring from the environment, with fakes for every AWS call."""

import json
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

import pytest

from shortlist.discovery.http import FetchResult, UrllibFetcher
from shortlist.intake import BoardRow, InMemoryStore, ScoringJob
from shortlist.intake.dataapi_store import StoreConfigurationError, data_api_store
from shortlist.intake.handler import (
    ConfigurationError,
    board_fetcher,
    guardrail_screen,
    make_poll_handler,
    make_scoring_handler,
    poll_handler,
    scoring_handler,
    sqs_client,
    time_left,
)
from shortlist.llm import ModelReply, ModelRequest
from shortlist.llm.bedrock import bedrock_scoring_model
from shortlist.scoring import s3_scoring_inputs, scoring_profile
from shortlist.screening import GuardrailsScreen, ScreenVerdict

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
BOARD = BoardRow(id="b1", company="Contoso Analytics", ats="lever", board_token="contoso")
ENV = {
    "SCORING_QUEUE_URL": "https://sqs.us-east-2.amazonaws.com/0/scoring",
    "MONTHLY_SPEND_LIMIT_USD": "35",
}
LIMIT_ENV = {
    "MONTHLY_SPEND_LIMIT_USD": "35",
    "SCORING_MODEL_ID": "global.anthropic.claude-sonnet-4-6",
}
LEVER_BODY = json.dumps(
    [
        {
            "id": "j1",
            "text": "Forward Deployed Engineer",
            "categories": {"location": "Remote"},
            "hostedUrl": "https://jobs.lever.co/contoso/j1",
            "descriptionPlain": "Work with customers.",
        }
    ]
).encode()


class Queue:
    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    def send_message(self, **kwargs: Any) -> dict[str, Any]:
        self.sent.append(kwargs)
        return {}


class Context:
    def get_remaining_time_in_millis(self) -> int:
        return 900_000


def test_the_poll_handler_queues_new_postings_and_logs_one_line(
    capsys: pytest.CaptureFixture[str],
) -> None:
    store = InMemoryStore([BOARD])
    queue = Queue()
    handler = make_poll_handler(
        lambda env: store,
        queue_factory=lambda env: queue,
        fetcher_factory=lambda: lambda url, etag: FetchResult(200, '"e1"', LEVER_BODY),
        clock=lambda: NOW,
        environ=ENV,
    )
    result = handler({}, Context())

    assert result == {
        "totals": {
            "boards_fetched": 1,
            "closed": 0,
            "edited": 0,
            "new": 1,
            "queued": 1,
            "retried": 0,
        },
        "errors": [],
    }
    assert [m["QueueUrl"] for m in queue.sent] == [ENV["SCORING_QUEUE_URL"]]
    logged = json.loads(capsys.readouterr().out)
    assert (logged["event"], logged["queued"], logged["model_calls"]) == ("daily_run", 1, 0)


def test_the_poll_handler_needs_its_queue() -> None:
    handler = make_poll_handler(lambda env: InMemoryStore(), environ={})
    with pytest.raises(ConfigurationError, match="SCORING_QUEUE_URL"):
        handler({}, None)


def test_the_deployed_handlers_use_the_aws_adapters() -> None:
    assert scoring_handler.__closure__ is not None
    factories = {cell.cell_contents for cell in scoring_handler.__closure__}
    assert {data_api_store, bedrock_scoring_model, s3_scoring_inputs} <= factories
    assert poll_handler.__closure__ is not None
    assert data_api_store in {cell.cell_contents for cell in poll_handler.__closure__}


def test_the_deployed_handlers_name_a_missing_database_setting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in ("DB_CLUSTER_ARN", "DB_SECRET_ARN", "DB_NAME"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("SCORING_QUEUE_URL", ENV["SCORING_QUEUE_URL"])
    monkeypatch.setenv("MONTHLY_SPEND_LIMIT_USD", "35")
    monkeypatch.setenv("SCORING_MODEL_ID", "global.anthropic.claude-sonnet-4-6")
    with pytest.raises(StoreConfigurationError, match="DB_CLUSTER_ARN"):
        poll_handler({}, None)
    with pytest.raises(StoreConfigurationError, match="DB_CLUSTER_ARN"):
        scoring_handler({"Records": []}, None)


def test_the_scoring_handler_scores_queued_postings(capsys: pytest.CaptureFixture[str]) -> None:
    store = InMemoryStore([BOARD])
    queue = Queue()
    make_poll_handler(
        lambda env: store,
        queue_factory=lambda env: queue,
        fetcher_factory=lambda: lambda url, etag: FetchResult(200, '"e1"', LEVER_BODY),
        clock=lambda: NOW,
        environ=ENV,
    )({}, None)
    capsys.readouterr()

    class Screen:
        def screen(self, text: str) -> ScreenVerdict:
            return ScreenVerdict(True)

    class Model:
        def complete(self, request: ModelRequest) -> ModelReply:
            return ModelReply(text=_reply(), model="fake", input_tokens=1000, output_tokens=100)

    profile = scoring_profile({"search": {"role_titles": ["Engineer"]}})
    handler = make_scoring_handler(
        lambda env: store,
        lambda env: Model(),
        lambda env: (profile, "context"),
        screen_factory=lambda env: Screen(),
        environ=LIMIT_ENV,
    )
    event = {"Records": [{"messageId": "m1", "body": queue.sent[0]["MessageBody"]}]}
    assert handler(event, None) == {"batchItemFailures": []}
    job = ScoringJob.model_validate_json(queue.sent[0]["MessageBody"])
    assert store.postings[job.posting_id].fit_score == 72
    logged = json.loads(capsys.readouterr().out)
    # Sonnet 4.6: 1,000 input tokens at $3 and 100 output at $15 per million, plus the screen.
    [spent] = store.spend.values()
    assert spent > 3000 + 1500
    assert logged == {
        "event": "scoring_batch",
        "model_calls": 1,
        "screen_calls": 1,
        "spent_micros": spent,
        "scored": 1,
        "errors": [],
    }


@pytest.mark.parametrize(
    ("env", "named"),
    [
        ({"SCORING_MODEL_ID": "global.anthropic.claude-sonnet-4-6"}, "MONTHLY_SPEND_LIMIT_USD"),
        ({"MONTHLY_SPEND_LIMIT_USD": "35"}, "SCORING_MODEL_ID"),
        ({**LIMIT_ENV, "MONTHLY_SPEND_LIMIT_USD": "lots"}, "not a number"),
        ({**LIMIT_ENV, "MONTHLY_SPEND_LIMIT_USD": "0"}, "positive"),
        ({**LIMIT_ENV, "MONTHLY_SPEND_LIMIT_USD": "nan"}, "positive"),
        ({**LIMIT_ENV, "SCORING_MODEL_ID": "global.anthropic.claude-opus-5-5"}, "no price"),
    ],
)
def test_the_scoring_handler_refuses_to_run_without_a_usable_limit(
    env: dict[str, str], named: str
) -> None:
    touched: list[str] = []

    def store(env: Mapping[str, str]) -> InMemoryStore:
        touched.append("store")
        return InMemoryStore()

    handler = make_scoring_handler(
        store,
        lambda env: pytest.fail("a model was built"),
        lambda env: pytest.fail("inputs were read"),
        screen_factory=lambda env: pytest.fail("a screen was built"),
        environ=env,
    )
    with pytest.raises(ConfigurationError, match=named):
        handler({"Records": []}, None)
    assert touched == []


def test_the_aws_clients_are_built_without_a_call() -> None:
    env = {"AWS_REGION": "us-east-2", "GUARDRAIL_ID": "g1", "GUARDRAIL_VERSION": "1"}
    assert hasattr(sqs_client(env), "send_message")
    screen = guardrail_screen(env)
    assert isinstance(screen, GuardrailsScreen)
    assert (screen.guardrail_id, screen.version) == ("g1", "1")
    with pytest.raises(ConfigurationError, match="GUARDRAIL_ID"):
        guardrail_screen({"GUARDRAIL_VERSION": "1"})
    assert isinstance(board_fetcher(), UrllibFetcher)


def test_time_left_reads_the_lambda_context() -> None:
    left = time_left(Context())
    assert left is not None
    assert left() == 900.0
    assert time_left(None) is None


def _reply() -> str:
    return json.dumps(
        {
            "requirements": {
                "must_have": [],
                "nice_to_have": [],
                "min_years_experience": None,
                "seniority": "unknown",
                "work_mode": "unknown",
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
            "score": 72,
            "rationale": "Fine.",
        }
    )
