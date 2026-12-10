"""``DraftingModel`` backed by the Claude API.

Credentials come from the environment: a sign-in made with ``ant auth login``
or ``ANTHROPIC_API_KEY``. Nothing here reads, stores or prints a credential.
"""

from typing import Any

import anthropic

from shortlist.tailoring.model import ModelError, ModelReply, ModelRequest

# Decision D2: Sonnet for tailoring; a larger model only if evals justify it.
DEFAULT_MODEL = "claude-sonnet-5-5"
MAX_OUTPUT_TOKENS = 16000
FALLBACK_BETA = "server-side-fallback-2026-07-01"


def request_params(request: ModelRequest, model: str) -> dict[str, Any]:
    """The Messages API request for ``request``.

    The instructions and fact sheet are system blocks, with a cache breakpoint
    after the fact sheet: they are the same for every posting, so later calls
    read them from the cache. The posting goes last because it always differs.
    The model has no tools.
    """
    return {
        "model": model,
        "max_tokens": MAX_OUTPUT_TOKENS,
        "system": [
            {"type": "text", "text": request.instructions},
            {"type": "text", "text": request.fact_sheet, "cache_control": {"type": "ephemeral"}},
        ],
        "messages": [{"role": "user", "content": request.message}],
        "output_config": {
            "effort": "high",
            "format": {"type": "json_schema", "schema": dict(request.schema)},
        },
        # If a safety classifier declines the request, the service retries it once on the
        # model it recommends for that case. ``ModelReply.model`` records which one answered.
        "betas": [FALLBACK_BETA],
        "fallbacks": "default",
    }


class ClaudeApiModel:
    def __init__(self, model: str = DEFAULT_MODEL, client: anthropic.Anthropic | None = None):
        self._model = model
        self._client = client

    def complete(self, request: ModelRequest) -> ModelReply:
        try:
            client = self._client or anthropic.Anthropic()
            response = client.beta.messages.create(**request_params(request, self._model))
        except anthropic.AuthenticationError as error:
            raise ModelError(
                "the Claude API rejected the credentials; sign in with `ant auth login` "
                "or set ANTHROPIC_API_KEY"
            ) from error
        except anthropic.RateLimitError as error:
            raise ModelError("the Claude API is rate limiting this account; try later") from error
        except anthropic.APIStatusError as error:
            raise ModelError(
                f"the Claude API returned HTTP {error.status_code} ({type(error).__name__})"
            ) from error
        except anthropic.APIConnectionError as error:
            raise ModelError("could not reach the Claude API") from error
        except anthropic.AnthropicError as error:
            # Raised before any request when no credential can be found.
            raise ModelError(
                f"the Claude API client could not start ({type(error).__name__}); sign in "
                "with `ant auth login` or set ANTHROPIC_API_KEY"
            ) from error
        return reply_from(response)


def reply_from(response: Any) -> ModelReply:
    """Turn an API response into a reply, refusing the cases with no usable text."""
    if response.stop_reason == "refusal":
        raise ModelError("the model declined this request")
    if response.stop_reason == "max_tokens":
        raise ModelError("the reply was cut off at the output limit")
    text = next((block.text for block in response.content if block.type == "text"), None)
    if text is None:
        raise ModelError("the reply contained no text")
    usage = response.usage
    return ModelReply(
        text=text,
        model=response.model,
        input_tokens=usage.input_tokens or 0,
        cached_input_tokens=usage.cache_read_input_tokens or 0,
        output_tokens=usage.output_tokens or 0,
    )
