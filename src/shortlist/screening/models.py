"""What a screen returns, and the interface every screen implements."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ScreenVerdict:
    safe: bool
    findings: tuple[str, ...] = ()
    """What the screen detected, such as ``PROMPT_ATTACK (HIGH)``. Empty when safe."""
    checked_characters: int = 0


class ScreenError(Exception):
    """The screen gave no verdict. The text must be treated as unscreened.

    The message is safe to print: it never contains the screened text.
    """


class PromptScreen(Protocol):
    def screen(self, text: str) -> ScreenVerdict:
        """Return a verdict on ``text``, or raise ``ScreenError``."""
        ...
