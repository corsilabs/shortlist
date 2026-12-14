"""``LanguageModel`` backed by the Claude API.

Credentials come from the environment: a sign-in made with ``ant auth login``
or ``ANTHROPIC_API_KEY``. Nothing here reads, stores or prints a credential.
"""

from dataclasses import replace
from typing import Any

import anthropic

from shortlist.llm.model import ModelError, ModelReply, ModelRequest
from shortlist.llm.request import (
    FALLBACK_BETA,
    SCORING,
    TAILORING,
    Effort,
    ModelSettings,
    request_params,
)

__all__ = [
    "FALLBACK_BETA",
    "SCORING",
    "TAILORING",
    "ClaudeApiModel",
    "Effort",
    "ModelSettings",
    "reply_from",
    "request_params",
]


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
