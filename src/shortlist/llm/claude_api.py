"""``LanguageModel`` backed by the Claude API.

Credentials come from the environment: a sign-in made with ``ant auth login``
or ``ANTHROPIC_API_KEY``. Nothing here reads, stores or prints a credential.
"""

from dataclasses import dataclass, replace
from typing import Any, Literal

import anthropic

from shortlist.llm.model import ModelError, ModelReply, ModelRequest

FALLBACK_BETA = "server-side-fallback-2026-07-01"

Effort = Literal["low", "medium", "high", "xhigh", "max"]


@dataclass(frozen=True)
class ModelSettings:
    """Which model a step uses and how hard it works. One value per step, below."""

    model: str
    effort: Effort
    max_tokens: int
    fallback: bool
    """Opt into the server-side retry of a declined request. Haiku has none (D35)."""


# Decision D2: Sonnet for tailoring; a larger model only if evals justify it.
TAILORING = ModelSettings("claude-sonnet-5-5", effort="high", max_tokens=16000, fallback=True)
# Decision D2: Haiku for scoring. Its replies are short; the limit leaves room for thinking.
SCORING = ModelSettings("claude-haiku-5-5", effort="medium", max_tokens=8000, fallback=False)


def request_params(request: ModelRequest, settings: ModelSettings) -> dict[str, Any]:
    """The Messages API request for ``request``.

    The instructions and context are system blocks, with a cache breakpoint
    after the context: they are the same for every posting, so later calls
    read them from the cache. The posting goes last because it always differs.
    The model has no tools.
    """
    params: dict[str, Any] = {
        "model": settings.model,
        "max_tokens": settings.max_tokens,
        "system": [
            {"type": "text", "text": request.instructions},
            {"type": "text", "text": request.context, "cache_control": {"type": "ephemeral"}},
        ],
        "messages": [{"role": "user", "content": request.message}],
        "output_config": {
            "effort": settings.effort,
            "format": {"type": "json_schema", "schema": dict(request.schema)},
        },
    }
    if settings.fallback:
        # If a safety classifier declines the request, the service retries it once on the
        # model it recommends for that case. ``ModelReply.model`` records which one answered.
        params["betas"] = [FALLBACK_BETA]
        params["fallbacks"] = "default"
    return params


class ClaudeApiModel:
    def __init__(
        self, settings: ModelSettings = TAILORING, client: anthropic.Anthropic | None = None
    ):
        self._settings = settings
        self._client = client

    @classmethod
    def named(cls, model: str, settings: ModelSettings = TAILORING) -> "ClaudeApiModel":
        """The adapter with ``settings``, but another model, as ``--model`` asks."""
        return cls(replace(settings, model=model))

    def complete(self, request: ModelRequest) -> ModelReply:
        try:
            client = self._client or anthropic.Anthropic()
            response = client.beta.messages.create(**request_params(request, self._settings))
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
        cache_write_input_tokens=getattr(usage, "cache_creation_input_tokens", None) or 0,
        output_tokens=usage.output_tokens or 0,
    )
