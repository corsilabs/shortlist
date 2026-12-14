"""Years of professional experience, counted by code from role dates (rule 4).

A model asked to read dates and add them up gets it wrong: in the first live
scoring run Haiku put four years of roles at "about three". So code counts, and
the model is handed the number.

How it counts:

- every month a role covers counts once, both end months included, so roles
  held at the same time (a side business beside a job) are not added twice;
- a role that is ``present`` runs to ``as_of``; nothing after ``as_of`` counts;
- a role with no end date counts its start month only, because nothing more is
  known;
- years are whole years, rounded down.

``as_of`` is passed in, not read from the clock, so the result is reproducible.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from shortlist.fact_sheet.models import Role

_YEAR_MONTH = re.compile(r"^[0-9]{4}-(0[1-9]|1[0-2])$")
_PRESENT = "present"


@dataclass(frozen=True, slots=True)
class Experience:
    months: int
    as_of: str

    @property
    def years(self) -> int:
        return self.months // 12


def experience_from(roles: Iterable[Role], as_of: str) -> Experience:
    if not _YEAR_MONTH.match(as_of):
        raise ValueError(f"as_of must be YYYY-MM, got {as_of!r}")
    last = _index(as_of)
    covered: set[int] = set()
    for role in roles:
        first = _index(role.start)
        if role.end is None:
            end = first
        elif role.end == _PRESENT:
            end = last
        else:
            end = _index(role.end)
        covered.update(range(first, min(end, last) + 1))
    return Experience(months=len(covered), as_of=as_of)


def _index(year_month: str) -> int:
    year, month = year_month.split("-")
    return int(year) * 12 + int(month) - 1
