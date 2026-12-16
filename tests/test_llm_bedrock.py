"""The Bedrock adapter: request mapping, usage, retries and errors, with a fake bedrock-runtime."""

import io
import json
from collections.abc import Callable
from dataclasses import replace
from typing import Any

import pytest
from botocore.exceptions import (  # type: ignore[import-untyped]
    ClientError,
    EndpointConnectionError,
    NoCredentialsError,
    ReadTimeoutError,
)

from shortlist.llm import ModelError, ModelRequest
from shortlist.llm.bedrock import (
    ANTHROPIC_VERSION,
    MAX_ATTEMPTS,
    BedrockModel,
    bedrock_scoring_model,
    invoke_body,
)
from shortlist.llm.claude_api import SCORING, TAILORING, request_params

PROFILE = "global.anthropic.claude-haiku-4-5-20251001-v1:0"
REQUEST = ModelRequest(
    instructions="Score the posting.",
    context='{"skills":["Python"]}',
    message="<posting>Forward Deployed Engineer</posting>",
    schema={"type": "object", "properties": {"score": {"type": "integer"}}},
)


def answer(
    *,
    text: str | None = '{"score": 80}',
    stop_reason: str = "end_turn",
    usage: dict[str, Any] | None = None,
    model: str | None = "claude-haiku-5-5",
) -> dict[str, Any]:
    content: list[dict[str, Any]] = [{"type": "thinking", "thinking": "", "signature": "s"}]
    if text is not None:
        content.append({"type": "text", "text": text})
    body: dict[str, Any] = {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "content": content,
        "stop_reason": stop_reason,
        "usage": usage
        if usage is not None
        else {
            "input_tokens": 120,
            "cache_read_input_tokens": 2048,
            "cache_creation_input_tokens": 0,
            "output_tokens": 40,
        },
    }
    if model is not None:
        body["model"] = model
    return {"body": io.BytesIO(json.dumps(body).encode()), "contentType": "application/json"}


def client_error(code: str, status: int) -> ClientError:
    return ClientError(
        {
            "Error": {"Code": code, "Message": "the posting text could be quoted here"},
            "ResponseMetadata": {"HTTPStatusCode": status},
        },
        "InvokeModel",
    )


class Runtime:
    """A fake bedrock-runtime client that plays back answers and errors in order."""

    def __init__(self, *outcomes: dict[str, Any] | Exception) -> None:
        self.outcomes = list(outcomes)
        self.calls: list[dict[str, Any]] = []

    def invoke_model(self, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(kwargs)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class Sleeps:
    def __init__(self) -> None:
        self.waited: list[float] = []

    def __call__(self, seconds: float) -> None:
        self.waited.append(seconds)


def model(runtime: Runtime, sleep: Callable[[float], None] | None = None) -> BedrockModel:
    return BedrockModel(PROFILE, client=runtime, sleep=sleep or Sleeps())


# The request


def test_the_body_is_the_claude_api_request_without_the_model_and_with_bedrocks_version() -> None:
    body = invoke_body(REQUEST, SCORING)
    expected = request_params(REQUEST, SCORING)
    del expected["model"]
    assert body == {**expected, "anthropic_version": ANTHROPIC_VERSION}
    assert ANTHROPIC_VERSION == "bedrock-2023-05-31"


def test_the_body_keeps_the_cache_breakpoint_and_schema_and_sends_no_effort() -> None:
    body = invoke_body(REQUEST, SCORING)
    assert body["system"] == [
        {"type": "text", "text": REQUEST.instructions},
        {"type": "text", "text": REQUEST.context, "cache_control": {"type": "ephemeral"}},
    ]
    assert body["messages"] == [{"role": "user", "content": REQUEST.message}]
    # D38: Haiku 4.5 rejects the effort parameter, so scoring sends none.
    assert body["output_config"] == {
        "format": {"type": "json_schema", "schema": dict(REQUEST.schema)},
    }
    assert body["max_tokens"] == SCORING.max_tokens
    assert "betas" not in body
    assert "fallbacks" not in body
    assert "tools" not in body


def test_the_model_is_called_once_with_the_profile_id_and_a_json_body() -> None:
    runtime = Runtime(answer())
    model(runtime).complete(REQUEST)
    [call] = runtime.calls
    assert call["modelId"] == PROFILE
    assert call["contentType"] == "application/json"
    assert call["accept"] == "application/json"
    assert json.loads(call["body"]) == invoke_body(REQUEST, SCORING)


def test_settings_that_ask_for_the_server_side_fallback_are_refused() -> None:
    # Bedrock has no server-side refusal fallback; asking for one must not pass silently.
    with pytest.raises(ValueError, match="fallback"):
        BedrockModel(PROFILE, settings=TAILORING, client=Runtime())


# The reply


def test_the_reply_carries_the_text_model_and_every_usage_count() -> None:
    usage = {
        "input_tokens": 120,
        "cache_read_input_tokens": 2048,
        "cache_creation_input_tokens": 512,
        "output_tokens": 40,
    }
    reply = model(Runtime(answer(usage=usage))).complete(REQUEST)
    assert reply.text == '{"score": 80}'
    assert reply.model == "claude-haiku-5-5"
    assert (reply.input_tokens, reply.cached_input_tokens, reply.cache_write_input_tokens) == (
        120,
        2048,
        512,
    )
    assert reply.output_tokens == 40


def test_missing_or_null_usage_counts_are_zero() -> None:
    usage = {"input_tokens": 7, "cache_read_input_tokens": None, "output_tokens": 3}
    reply = model(Runtime(answer(usage=usage))).complete(REQUEST)
    assert (reply.cached_input_tokens, reply.cache_write_input_tokens) == (0, 0)


def test_a_body_without_a_model_name_reports_the_profile() -> None:
    reply = model(Runtime(answer(model=None))).complete(REQUEST)
    assert reply.model == PROFILE


@pytest.mark.parametrize(
    ("kwargs", "problem"),
    [
        ({"stop_reason": "refusal"}, "declined"),
        ({"stop_reason": "max_tokens"}, "cut off"),
        ({"text": None}, "no text"),
    ],
)
def test_replies_without_usable_text_are_errors(kwargs: dict[str, Any], problem: str) -> None:
    with pytest.raises(ModelError, match=problem):
        model(Runtime(answer(**kwargs))).complete(REQUEST)


def test_a_body_that_is_not_json_is_an_error() -> None:
    runtime = Runtime({"body": io.BytesIO(b"<html>")})
    with pytest.raises(ModelError, match="not JSON"):
        model(runtime).complete(REQUEST)


# Retries


@pytest.mark.parametrize(
    "error",
    [
        client_error("ThrottlingException", 429),
        client_error("ServiceUnavailableException", 503),
        client_error("InternalServerException", 500),
        client_error("ModelNotReadyException", 429),
        client_error("SomethingNew", 502),
        EndpointConnectionError(endpoint_url="https://bedrock-runtime.us-east-2.amazonaws.com"),
    ],
)
def test_throttling_and_server_errors_are_retried(error: Exception) -> None:
    sleeps = Sleeps()
    runtime = Runtime(error, answer())
    reply = model(runtime, sleeps).complete(REQUEST)
    assert reply.text == '{"score": 80}'
    assert len(runtime.calls) == 2
    assert sleeps.waited == [1.0]


def test_retries_are_bounded_and_back_off() -> None:
    sleeps = Sleeps()
    runtime = Runtime(*[client_error("ThrottlingException", 429)] * MAX_ATTEMPTS)
    with pytest.raises(ModelError, match=rf"after {MAX_ATTEMPTS} attempts \(ThrottlingException\)"):
        model(runtime, sleeps).complete(REQUEST)
    assert len(runtime.calls) == MAX_ATTEMPTS == 3
    assert sleeps.waited == [1.0, 2.0]


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (client_error("AccessDeniedException", 403), "denied access"),
        (client_error("ResourceNotFoundException", 404), "no model"),
        (client_error("ValidationException", 400), r"rejected the request \(ValidationException"),
        (client_error("ModelTimeoutException", 408), r"HTTP 408 \(ModelTimeoutException\)"),
        (client_error("ModelErrorException", 424), r"HTTP 424 \(ModelErrorException\)"),
        (NoCredentialsError(), r"could not call Bedrock \(NoCredentialsError\)"),
        (ReadTimeoutError(endpoint_url="https://bedrock-runtime"), r"\(ReadTimeoutError\)"),
    ],
)
def test_other_failures_are_model_errors_without_a_retry(error: Exception, message: str) -> None:
    sleeps = Sleeps()
    runtime = Runtime(error)
    with pytest.raises(ModelError, match=message) as raised:
        model(runtime, sleeps).complete(REQUEST)
    assert len(runtime.calls) == 1
    assert sleeps.waited == []
    # The service's own message can quote the request, so it never reaches the error.
    assert "posting" not in str(raised.value)


# The factory


def test_the_factory_reads_the_profile_and_region_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    made: list[tuple[str, dict[str, Any]]] = []

    def fake_client(service: str, **kwargs: Any) -> Runtime:
        made.append((service, kwargs))
        return Runtime(answer())

    monkeypatch.setattr("boto3.client", fake_client)
    found = bedrock_scoring_model({"SCORING_MODEL_ID": PROFILE, "AWS_REGION": "us-west-2"})
    assert isinstance(found, BedrockModel)
    assert found.model_id == PROFILE
    assert found.settings == SCORING
    [(service, kwargs)] = made
    assert service == "bedrock-runtime"
    assert kwargs["region_name"] == "us-west-2"
    # Retries happen in BedrockModel, so the SDK's own must be off or they multiply.
    assert kwargs["config"].retries == {"total_max_attempts": 1, "mode": "standard"}


def test_the_factory_defaults_to_ohio(monkeypatch: pytest.MonkeyPatch) -> None:
    regions: list[str] = []
    monkeypatch.setattr(
        "boto3.client", lambda service, **kwargs: regions.append(kwargs["region_name"])
    )
    bedrock_scoring_model({"SCORING_MODEL_ID": "us.anthropic.claude-haiku-5-5"})
    assert regions == ["us-east-2"]


@pytest.mark.parametrize("value", ["", "  "])
def test_the_factory_needs_a_model_id(value: str) -> None:
    with pytest.raises(ModelError, match="SCORING_MODEL_ID is not set"):
        bedrock_scoring_model({"SCORING_MODEL_ID": value})
    with pytest.raises(ModelError, match="SCORING_MODEL_ID is not set"):
        bedrock_scoring_model({})


@pytest.mark.parametrize(
    "value", ["anthropic.claude-haiku-5-5", "claude-haiku-5-5", "eu.anthropic.claude-haiku-5-5"]
)
def test_the_factory_refuses_an_id_that_is_not_a_us_or_global_profile(value: str) -> None:
    # 5.5 models have no in-Region option (AGENTS.md section 5): a bare model ID always fails.
    with pytest.raises(ModelError, match="inference profile"):
        bedrock_scoring_model({"SCORING_MODEL_ID": value})


def test_the_factory_accepts_an_inference_profile_arn(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("boto3.client", lambda service, **kwargs: Runtime())
    arn = (
        "arn:aws:bedrock:us-east-2:111122223333:inference-profile/global.anthropic.claude-haiku-5-5"
    )
    found = bedrock_scoring_model({"SCORING_MODEL_ID": arn})
    assert isinstance(found, BedrockModel)
    assert found.model_id == arn


def test_settings_can_be_replaced_for_another_step() -> None:
    settings = replace(SCORING, effort="low")
    body = invoke_body(REQUEST, settings)
    assert body["output_config"]["effort"] == "low"


def test_the_claude_api_adapter_reports_cache_writes_too() -> None:
    from types import SimpleNamespace

    from shortlist.llm.claude_api import reply_from as api_reply_from

    response = SimpleNamespace(
        stop_reason="end_turn",
        content=[SimpleNamespace(type="text", text="{}")],
        model="claude-haiku-5-5",
        usage=SimpleNamespace(
            input_tokens=5,
            cache_read_input_tokens=0,
            cache_creation_input_tokens=900,
            output_tokens=2,
        ),
    )
    assert api_reply_from(response).cache_write_input_tokens == 900
