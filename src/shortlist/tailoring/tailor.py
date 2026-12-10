"""Draft a selection for a posting, check it, and repair it at most once.

The model proposes; the hard checks decide. A draft that fails gets one
automatic repair with the failures as instructions (decision D24). If the
repair fails too, the result says so and nothing further is tried: repeated
retries would hide a prompt problem that should be fixed at its source.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass

from shortlist.fact_sheet import FactSheet
from shortlist.pipeline import Evaluation, evaluate
from shortlist.rendering import RenderInput
from shortlist.report import clean_keywords
from shortlist.tailoring.model import DraftingModel, ModelReply, ModelRequest
from shortlist.tailoring.prompt import (
    INSTRUCTIONS,
    fact_sheet_view,
    output_schema,
    posting_message,
    repair_message,
)
from shortlist.validation import DEFAULT_MAX_PAGES

MAX_REPAIRS = 1


@dataclass(frozen=True)
class Draft:
    reply: ModelReply
    raw_selection: object
    """The reply's ``selection`` as parsed JSON, or ``None`` if the reply had none."""
    keywords: tuple[str, ...]
    """The posting terms the model listed, cleaned as untrusted text."""
    evaluation: Evaluation


@dataclass(frozen=True)
class TailorResult:
    drafts: tuple[Draft, ...]
    """The first draft, then the repair if one was needed."""

    @property
    def final(self) -> Draft:
        return self.drafts[-1]

    @property
    def passed(self) -> bool:
        return self.final.evaluation.passed


def tailor(
    posting: str,
    sheet: FactSheet,
    model: DraftingModel,
    *,
    approved: Sequence[RenderInput] = (),
    max_pages: int = DEFAULT_MAX_PAGES,
) -> TailorResult:
    """Ask ``model`` for a resume selection for ``posting`` and run every hard check on it.

    Raises ``ModelError`` if the model service gives no usable reply, and
    ``RenderError`` if a checked selection cannot be rendered.
    """
    instructions, facts, schema = INSTRUCTIONS, fact_sheet_view(sheet), output_schema()

    def attempt(message: str) -> Draft:
        reply = model.complete(ModelRequest(instructions, facts, message, schema))
        raw_selection, keywords = _parse(reply.text)
        evaluation = evaluate(raw_selection, sheet, approved=approved, max_pages=max_pages)
        return Draft(reply, raw_selection, keywords, evaluation)

    drafts = [attempt(posting_message(posting, max_pages))]
    for _ in range(MAX_REPAIRS):
        failed = drafts[-1]
        if failed.evaluation.passed:
            break
        message = repair_message(posting, max_pages, failed.reply.text, failed.evaluation.failures)
        drafts.append(attempt(message))
    return TailorResult(tuple(drafts))


def _parse(text: str) -> tuple[object, tuple[str, ...]]:
    """Split a reply into its selection and its keywords.

    A reply that is not the expected JSON yields no selection, which hard
    check 1 then reports like any other malformed draft.
    """
    try:
        reply = json.loads(text)
    except json.JSONDecodeError:
        return None, ()
    if not isinstance(reply, dict):
        return None, ()
    listed = reply.get("posting_keywords")
    terms = [term for term in listed if isinstance(term, str)] if isinstance(listed, list) else []
    return reply.get("selection"), clean_keywords(terms)
