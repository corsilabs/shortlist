"""The prompt-injection screen every outside text passes before a model reads it (rule 7).

``PromptScreen`` is the interface; ``GuardrailsScreen`` is the adapter for the
Bedrock Guardrails prompt-attack filter. The screen fails closed: if it cannot
give a verdict, the caller must not send the text to a model.
"""

from shortlist.screening.guardrails import (
    CHUNK_CHARACTERS,
    OVERLAP_CHARACTERS,
    GuardrailClient,
    GuardrailsScreen,
    chunks,
)
from shortlist.screening.models import PromptScreen, ScreenError, ScreenVerdict

__all__ = [
    "CHUNK_CHARACTERS",
    "OVERLAP_CHARACTERS",
    "GuardrailClient",
    "GuardrailsScreen",
    "PromptScreen",
    "ScreenError",
    "ScreenVerdict",
    "chunks",
]
