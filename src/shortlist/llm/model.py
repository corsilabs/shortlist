"""What every caller sends a model, and what it gets back.

A request has a stable part (``instructions`` and ``context``), which the
service can cache because it is the same for every posting, and a part that
changes every time (``message``). The reply is text that must match ``schema``;
the caller still parses and checks it, because a model can be wrong.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class ModelRequest:
    instructions: str
    """The rules. The same text for every posting."""
    context: str
    """What the model works from, such as the fact sheet. The same until it changes."""
    message: str
    """The posting, and on a repair the failed draft and what was wrong with it."""
    schema: Mapping[str, Any]
    """JSON Schema the reply must match."""


@dataclass(frozen=True)
class ModelReply:
    text: str
    model: str
    """The model that produced the text, as the service reports it."""
    input_tokens: int = 0
    """Input tokens billed at the full rate."""
    cached_input_tokens: int = 0
    """Input tokens read from the cache, billed at a fraction of the full rate."""
    cache_write_input_tokens: int = 0
    """Input tokens written to the cache, billed at more than the full rate."""
    output_tokens: int = 0


class ModelError(Exception):
    """The model service returned no usable reply.

    The message is safe to print: it never contains a credential, the posting
    or the fact sheet.
    """


class LanguageModel(Protocol):
    def complete(self, request: ModelRequest) -> ModelReply:
        """Return the model's reply, or raise ``ModelError``."""
        ...
