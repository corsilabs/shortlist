"""The tailoring step: a model drafts a selection for a posting, and code checks it."""

from shortlist.tailoring.model import DraftingModel, ModelError, ModelReply, ModelRequest
from shortlist.tailoring.prompt import (
    INSTRUCTIONS,
    fact_sheet_view,
    output_schema,
    posting_message,
    repair_message,
)
from shortlist.tailoring.tailor import MAX_REPAIRS, Draft, TailorResult, tailor

__all__ = [
    "INSTRUCTIONS",
    "MAX_REPAIRS",
    "Draft",
    "DraftingModel",
    "ModelError",
    "ModelReply",
    "ModelRequest",
    "TailorResult",
    "fact_sheet_view",
    "output_schema",
    "posting_message",
    "repair_message",
    "tailor",
]
