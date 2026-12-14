"""``PromptScreen`` backed by the Bedrock Guardrails prompt-attack filter.

The filter runs through ``ApplyGuardrail`` with ``source="INPUT"``, which
evaluates all the content sent as user input; input tags are only needed when a
guardrail runs inside a model call. The guardrail itself (Standard tier, prompt
attack on input, block) is defined in CDK, not here.

Long text is checked in overlapping pieces. The per-request input limit was not
found in AWS's documentation (open question B23), so the piece size is kept
small. The overlap means an attack split across a boundary is still seen whole
in one piece, as long as it is shorter than the overlap.

The client is passed in, so this module needs no AWS SDK and tests need no
network. In production it is a ``boto3`` ``bedrock-runtime`` client.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from shortlist.screening.models import ScreenError, ScreenVerdict

CHUNK_CHARACTERS = 5_000
OVERLAP_CHARACTERS = 500

_INTERVENED = "GUARDRAIL_INTERVENED"
_NO_ACTION = "NONE"


class GuardrailClient(Protocol):
    def apply_guardrail(self, **kwargs: Any) -> Mapping[str, Any]: ...


def chunks(text: str, size: int = CHUNK_CHARACTERS, overlap: int = OVERLAP_CHARACTERS) -> list[str]:
    """Split ``text`` into pieces of at most ``size`` that share ``overlap`` characters."""
    if not 0 <= overlap < size:
        raise ValueError("overlap must be at least 0 and less than size")
    if len(text) <= size:
        return [text]
    step = size - overlap
    return [text[start : start + size] for start in range(0, len(text) - overlap, step)]


@dataclass(frozen=True)
class GuardrailsScreen:
    client: GuardrailClient
    guardrail_id: str
    version: str
    """A published version number. ``DRAFT`` is for trying a change, not for production."""

    def screen(self, text: str) -> ScreenVerdict:
        for piece in chunks(text):
            response = self._apply(piece)
            action = response.get("action")
            if action == _INTERVENED:
                # One unsafe piece makes the whole text unsafe; the rest need not be paid for.
                return ScreenVerdict(False, _findings(response), len(text))
            if action != _NO_ACTION:
                raise ScreenError(f"the guardrail returned an unknown action ({action!r})")
        return ScreenVerdict(True, (), len(text))

    def _apply(self, piece: str) -> Mapping[str, Any]:
        try:
            return self.client.apply_guardrail(
                guardrailIdentifier=self.guardrail_id,
                guardrailVersion=self.version,
                source="INPUT",
                content=[{"text": {"text": piece}}],
            )
        # The AWS SDK raises its own error classes, which this module does not import.
        # Any failure means no verdict, and no verdict means the text is not screened.
        except Exception as error:
            raise ScreenError(
                f"the guardrail could not be applied ({type(error).__name__})"
            ) from error


def _findings(response: Mapping[str, Any]) -> tuple[str, ...]:
    """The filters that blocked, as ``TYPE (CONFIDENCE)``, from every assessment."""
    found: list[str] = []
    for assessment in response.get("assessments") or ():
        policy = assessment.get("contentPolicy") or {}
        for entry in policy.get("filters") or ():
            if entry.get("action") == "BLOCKED":
                found.append(f"{entry.get('type', 'UNKNOWN')} ({entry.get('confidence', '?')})")
    return tuple(found) or ("blocked by the guardrail",)
