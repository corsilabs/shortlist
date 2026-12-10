"""The outcome of one hard check."""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from shortlist.errors import Issue

CHECK_NAMES = {
    1: "schema and references",
    2: "role identity matches the fact sheet",
    3: "rephrases keep numbers and add no technology",
    4: "skills come from the fact sheet",
    5: "summary sentences cite facts",
    6: "contact, education, certifications, leadership and interests match",
    7: "titles and dates match approved resumes",
    8: "page count",
    9: "files read back as the expected text",
    10: "layout is parser-safe",
    11: "no hidden text",
    12: "rendering is repeatable",
    13: "must-include entries are present",
}


class Status(StrEnum):
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    """Not run, because an earlier check it depends on failed."""


@dataclass(frozen=True, slots=True)
class CheckResult:
    check: int
    """The check's number in docs/architecture.md section 6."""
    status: Status
    issues: tuple[Issue, ...] = ()

    @property
    def name(self) -> str:
        return CHECK_NAMES[self.check]


def result(check: int, issues: Iterable[Issue]) -> CheckResult:
    found = tuple(issues)
    return CheckResult(check, Status.FAILED if found else Status.PASSED, found)


def skipped(check: int) -> CheckResult:
    return CheckResult(check, Status.SKIPPED)
