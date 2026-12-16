"""The model settings and the Messages request body, shared by every adapter.

The Claude API adapter and the Bedrock adapter send the same body, so a step
behaves the same locally and in AWS. This module imports no SDK: the intake
Lambda bundle ships without the ``anthropic`` package (``IntakeStack``).
"""

from dataclasses import dataclass
from typing import Any, Literal

from shortlist.llm.model import ModelRequest

FALLBACK_BETA = "server-side-fallback-2026-07-01"

Effort = Literal["low", "medium", "high", "xhigh", "max"]


@dataclass(frozen=True)
class ModelSettings:
    """Which model a step uses and how hard it works. One value per step, below."""

    model: str
    effort: Effort | None
    """``None`` sends no effort. Haiku 4.5 rejects the parameter; scoring sends none (D38)."""
    max_tokens: int
    fallback: bool
    """Opt into the server-side retry of a declined request. Haiku has none (D35)."""


# Decision D2: Sonnet for tailoring; a larger model only if evals justify it.
TAILORING = ModelSettings("claude-sonnet-5-5", effort="high", max_tokens=16000, fallback=True)
# Decisions D2, D38: Haiku 5.5 was planned for scoring; Sonnet 4.6 scores until AWS opens the
# 5.x models to this account. Sent with no effort and no thinking, as it was measured; a reply
# is a few hundred tokens.
SCORING = ModelSettings("claude-sonnet-4-6", effort=None, max_tokens=4000, fallback=False)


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
            "format": {"type": "json_schema", "schema": dict(request.schema)},
        },
    }
    if settings.effort is not None:
        params["output_config"]["effort"] = settings.effort
    if settings.fallback:
        # If a safety classifier declines the request, the service retries it once on the
        # model it recommends for that case. ``ModelReply.model`` records which one answered.
        params["betas"] = [FALLBACK_BETA]
        params["fallbacks"] = "default"
    return params
