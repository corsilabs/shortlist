"""The hard checks from docs/architecture.md section 6.

A draft that fails any hard check is blocked. These are code, not prompt
instructions: the model is never trusted to follow the rules it was given.
"""

from shortlist.validation.render_checks import validate_render_input
from shortlist.validation.results import CheckResult, Status
from shortlist.validation.selection_checks import SelectionReport, validate_selection

__all__ = [
    "CheckResult",
    "SelectionReport",
    "Status",
    "validate_render_input",
    "validate_selection",
]
