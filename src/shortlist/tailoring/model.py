"""The boundary between the pipeline and whichever service runs the model.

The tailoring step depends only on ``DraftingModel``. Today one adapter calls
the Claude API directly; the deployed system will call Bedrock through
AgentCore. Tests use a fake, so they never spend money or need credentials.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class ModelRequest:
    instructions: str
    """The rules. The same text for every posting."""
    fact_sheet: str
    """What the model may choose from. The same text until the fact sheet changes."""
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
    cached_input_tokens: int = 0
    output_tokens: int = 0


class ModelError(Exception):
    """The model service returned no usable reply.

    The message is safe to print: it never contains a credential, the posting
    or the fact sheet.
    """


class DraftingModel(Protocol):
    def complete(self, request: ModelRequest) -> ModelReply:
        """Return the model's reply, or raise ``ModelError``."""
        ...
