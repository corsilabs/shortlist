"""``LanguageModel`` backed by Amazon Bedrock, through ``bedrock-runtime`` ``InvokeModel``.

The request body is the Claude API request from ``claude_api.request_params``,
with the model moved to ``modelId`` and Bedrock's ``anthropic_version`` added. So
the instructions, the cache breakpoint after the context, the effort (when the
step sets one) and the JSON Schema reach Bedrock exactly as they reach the Claude
API, and an eval run on one holds for the other. Converse was not used: it has its
own message shape, so this module would have to translate caching, effort and the
output format into it.

Claude 5.5 models have no in-Region option in us-east-2, so ``modelId`` is a
cross-Region inference profile (``global.`` or ``us.``), never a bare model ID.
Sonnet 4.6, the scorer until AWS opens the 5.x models to this account (D38),
is called the same way: the global profile is its cheapest route.

Throttling and server errors are retried here, a bounded number of times, and the
AWS SDK's own retries are turned off so the two do not multiply. Every other
failure is a ``ModelError`` whose message never contains the request: Bedrock's
error text can quote it, so only the error code and HTTP status are kept.

Credentials come from the AWS SDK's usual chain (the Lambda role, or
``AWS_PROFILE`` after an SSO sign-in). Nothing here reads or prints one.
"""

import json
import time
from collections.abc import Callable, Mapping
from typing import Any, Protocol

from shortlist.llm.model import LanguageModel, ModelError, ModelReply, ModelRequest
from shortlist.llm.request import SCORING, ModelSettings, request_params

ANTHROPIC_VERSION = "bedrock-2023-05-31"
"""The ``anthropic_version`` an InvokeModel body for Claude must carry."""
DEFAULT_REGION = "us-east-2"  # D33
MODEL_ID_VARIABLE = "SCORING_MODEL_ID"

MAX_ATTEMPTS = 3
"""Calls per request, the first included. The scoring queue retries a failed message too."""
FIRST_WAIT_SECONDS = 1.0
"""The wait before the second attempt; it doubles before each one after."""
READ_TIMEOUT_SECONDS = 60
"""A scoring reply takes seconds; a minute without one is a failure, not a slow reply."""

_RETRYABLE_CODES = frozenset(
    {
        "ThrottlingException",
        "ServiceUnavailableException",
        "InternalServerException",
        "ModelNotReadyException",
    }
)
_PROFILE_PREFIXES = ("global.", "us.", "arn:aws:bedrock:")


class InvokeClient(Protocol):
    def invoke_model(self, **kwargs: Any) -> Mapping[str, Any]: ...


def invoke_body(request: ModelRequest, settings: ModelSettings) -> dict[str, Any]:
    """The InvokeModel body: the Claude API request, less the model, plus the version."""
    body = request_params(request, settings)
    del body["model"]
    body["anthropic_version"] = ANTHROPIC_VERSION
    return body


class BedrockModel:
    def __init__(
        self,
        model_id: str,
        settings: ModelSettings = SCORING,
        *,
        client: InvokeClient,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if settings.fallback:
            # The server-side refusal fallback is a Claude API feature that Bedrock does not
            # offer. Sending it would fail; dropping it would change what the step was promised.
            raise ValueError(
                "Bedrock has no server-side refusal fallback; use settings with fallback=False"
            )
        self.model_id = model_id
        self.settings = settings
        self._client = client
        self._sleep = sleep

    def complete(self, request: ModelRequest) -> ModelReply:
        body = json.dumps(invoke_body(request, self.settings))
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = self._client.invoke_model(
                    modelId=self.model_id,
                    contentType="application/json",
                    accept="application/json",
                    body=body,
                )
            except Exception as error:
                reason = _retryable(error)
                if reason is None:
                    raise _model_error(error, self.model_id) from error
                if attempt == MAX_ATTEMPTS:
                    raise ModelError(
                        f"Bedrock is still failing after {MAX_ATTEMPTS} attempts ({reason})"
                    ) from error
                self._sleep(FIRST_WAIT_SECONDS * 2 ** (attempt - 1))
                continue
            return reply_from(response, self.model_id)
        raise AssertionError("unreachable")  # pragma: no cover


def reply_from(response: Mapping[str, Any], model_id: str) -> ModelReply:
    """Turn an InvokeModel response into a reply, refusing the cases with no usable text."""
    try:
        message = json.loads(response["body"].read())
    except (KeyError, ValueError) as error:
        raise ModelError("Bedrock's reply was not JSON") from error
    stop_reason = message.get("stop_reason")
    if stop_reason == "refusal":
        raise ModelError("the model declined this request")
    if stop_reason == "max_tokens":
        raise ModelError("the reply was cut off at the output limit")
    text = next(
        (
            block.get("text")
            for block in message.get("content") or []
            if block.get("type") == "text"
        ),
        None,
    )
    if not isinstance(text, str):
        raise ModelError("the reply contained no text")
    usage = message.get("usage") or {}
    return ModelReply(
        text=text,
        model=message.get("model") or model_id,
        input_tokens=usage.get("input_tokens") or 0,
        cached_input_tokens=usage.get("cache_read_input_tokens") or 0,
        cache_write_input_tokens=usage.get("cache_creation_input_tokens") or 0,
        output_tokens=usage.get("output_tokens") or 0,
    )


def _error_code(error: Exception) -> tuple[str, int]:
    """The AWS error code and HTTP status of a ``ClientError``, read without importing it."""
    details = getattr(error, "response", None)
    if not isinstance(details, Mapping):
        return "", 0
    code = str((details.get("Error") or {}).get("Code") or "")
    status = int((details.get("ResponseMetadata") or {}).get("HTTPStatusCode") or 0)
    return code, status


def _retryable(error: Exception) -> str | None:
    """Why ``error`` is worth another attempt, or None if it is not."""
    code, status = _error_code(error)
    if code in _RETRYABLE_CODES or status == 429 or status >= 500:
        return code or f"HTTP {status}"
    # Could not connect at all: nothing was sent, so trying again costs nothing. A read
    # timeout is not retried: the model may still be working, and the queue retries later.
    if type(error).__name__ in {"EndpointConnectionError", "ConnectTimeoutError"}:
        return type(error).__name__
    return None


def _model_error(error: Exception, model_id: str) -> ModelError:
    code, status = _error_code(error)
    if code == "AccessDeniedException":
        return ModelError(
            f"Bedrock denied access to {model_id} (AccessDeniedException): check the role's "
            "bedrock:InvokeModel permission and that model access is enabled in this account"
        )
    if code == "ResourceNotFoundException":
        return ModelError(f"Bedrock has no model or inference profile {model_id} in this Region")
    if code == "ValidationException":
        return ModelError("Bedrock rejected the request (ValidationException)")
    if code:
        return ModelError(f"Bedrock returned HTTP {status} ({code})")
    return ModelError(f"the AWS SDK could not call Bedrock ({type(error).__name__})")


def bedrock_scoring_model(env: Mapping[str, str]) -> LanguageModel:
    """The scoring model (Sonnet 4.6 for now, D38) on Bedrock, from the function's environment.

    - ``SCORING_MODEL_ID``: a ``global.`` or ``us.`` inference profile ID, or its ARN.
    - ``AWS_REGION``: set by Lambda; us-east-2 by default (D33).
    """
    model_id = env.get(MODEL_ID_VARIABLE, "").strip()
    if not model_id:
        raise ModelError(f"the environment variable {MODEL_ID_VARIABLE} is not set")
    if not model_id.startswith(_PROFILE_PREFIXES):
        raise ModelError(
            f"{MODEL_ID_VARIABLE} must be a global. or us. inference profile, the only routes "
            f"to the Claude models the scorer uses here; got {model_id!r}"
        )
    import boto3  # type: ignore[import-untyped]
    from botocore.config import Config  # type: ignore[import-untyped]

    config = Config(
        retries={"total_max_attempts": 1, "mode": "standard"},
        connect_timeout=5,
        read_timeout=READ_TIMEOUT_SECONDS,
    )
    client = boto3.client(
        "bedrock-runtime", region_name=env.get("AWS_REGION", DEFAULT_REGION), config=config
    )
    return BedrockModel(model_id, SCORING, client=client)
