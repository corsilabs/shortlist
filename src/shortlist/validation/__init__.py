"""The hard checks from docs/architecture.md section 6.

A draft that fails any hard check is blocked. These are code, not prompt
instructions: the model is never trusted to follow the rules it was given.
"""

from shortlist.validation.documents import RenderedFiles, similarity
from shortlist.validation.file_checks import DEFAULT_MAX_PAGES, validate_files
from shortlist.validation.history_check import check_history
from shortlist.validation.render_checks import validate_render_input
from shortlist.validation.results import CheckResult, Status
from shortlist.validation.selection_checks import SelectionReport, validate_selection
from shortlist.validation.stability import check_stability

__all__ = [
    "DEFAULT_MAX_PAGES",
    "CheckResult",
    "RenderedFiles",
    "SelectionReport",
    "Status",
    "check_history",
    "check_stability",
    "similarity",
    "validate_files",
    "validate_render_input",
    "validate_selection",
]
