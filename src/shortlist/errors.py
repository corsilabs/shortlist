"""Structured validation failures.

Every check in this package reports problems as ``Issue`` values rather than
free text, so callers (the CLI today, the tracker and eval suite later) can
group, count and assert on them by code.
"""

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Issue:
    """One problem found in a document.

    ``code`` is a stable machine-readable identifier. ``path`` locates the
    problem as slash-separated keys and indexes (``roles/0/facts/2/id``), or is
    empty for the document as a whole.
    """

    code: str
    path: str
    message: str

    def __str__(self) -> str:
        return f"[{self.code}] {self.path or '<root>'}: {self.message}"


class DocumentError(Exception):
    """A document could not be loaded. Carries every issue found."""

    document = "document"

    def __init__(self, issues: Iterable[Issue]) -> None:
        self.issues: tuple[Issue, ...] = tuple(issues)
        if not self.issues:
            raise ValueError(f"{type(self).__name__} needs at least one issue")
        lines = "\n".join(f"  {issue}" for issue in self.issues)
        super().__init__(f"{self.document} is invalid ({len(self.issues)} issue(s)):\n{lines}")


class FactSheetError(DocumentError):
    """The fact sheet could not be loaded."""

    document = "fact sheet"


class RenderError(Exception):
    """A renderer could not produce a file from valid render input."""
