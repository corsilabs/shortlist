"""Hard check 7: titles and dates agree with every resume approved before.

Two employers must never be told different things about the same job. A
career may grow (a new title, a current job that has since ended), but what
an approved resume already said cannot be rewritten.
"""

from collections.abc import Iterator, Sequence

from shortlist.errors import Issue
from shortlist.rendering import RenderInput, RenderPosition, RenderRole
from shortlist.validation.results import CheckResult, result

_PRESENT = "Present"
_RANGE_SEPARATOR = " - "


def check_history(resume: RenderInput, approved: Sequence[RenderInput]) -> CheckResult:
    """Compare ``resume`` with each previously approved render input."""
    return result(7, _history(resume, approved))


def _history(resume: RenderInput, approved: Sequence[RenderInput]) -> Iterator[Issue]:
    current = {role.employer: (index, role) for index, role in enumerate(resume.roles)}
    reported: set[tuple[int, str]] = set()
    for earlier in approved:
        for earlier_role in earlier.roles:
            if earlier_role.employer not in current:
                continue  # not on this resume, so nothing to contradict
            index, role = current[earlier_role.employer]
            for problem in _contradictions(role, earlier_role):
                if (index, problem) not in reported:
                    reported.add((index, problem))
                    # Names the field only: titles and dates are personal data.
                    yield Issue("history-rewritten", f"roles/{index}/positions", problem)


def _contradictions(role: RenderRole, earlier: RenderRole) -> Iterator[str]:
    by_title = {position.title: position for position in role.positions}
    for was in earlier.positions:
        now = by_title.get(was.title)
        if now is None:
            yield "a title on an approved resume is missing or renamed"
        elif not _dates_consistent(was, now):
            yield "the dates for a title differ from an approved resume"


def _dates_consistent(was: RenderPosition, now: RenderPosition) -> bool:
    if was.dates == now.dates:
        return True
    if was.dates is None or now.dates is None:
        return False
    was_start, _, was_end = was.dates.partition(_RANGE_SEPARATOR)
    now_start, _, _ = now.dates.partition(_RANGE_SEPARATOR)
    # A job that was current when approved may have ended since. Nothing else may change.
    return was_start == now_start and was_end == _PRESENT
