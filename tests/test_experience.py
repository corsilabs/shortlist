"""Years of experience are counted by code from role dates, never estimated by a model."""

from typing import Any

import pytest

from shortlist.fact_sheet import Fact, Role
from shortlist.fact_sheet.experience import Experience, experience_from


def _role(start: str, end: Any = "present", slug: str = "r") -> Role:
    fact = Fact(id=f"{slug}-fact", text="Did a thing.", skills=())
    return Role(id=slug, employer="E", title="T", start=start, end=end, facts=(fact,))


def test_one_role_counts_both_end_months() -> None:
    assert experience_from([_role("2023-01", "2023-12")], as_of="2026-12").months == 12


def test_a_current_role_runs_to_the_as_of_month() -> None:
    found = experience_from([_role("2023-01")], as_of="2026-12")

    assert (found.months, found.years) == (48, 4)


def test_overlapping_roles_are_counted_once() -> None:
    roles = [
        _role("2023-01", "present", "side-business"),
        _role("2023-01", "2023-09", "a"),
        _role("2023-09", "2025-01", "b"),
        _role("2025-01", "present", "c"),
    ]

    assert experience_from(roles, as_of="2026-12").months == 48


def test_gaps_between_roles_are_not_counted() -> None:
    roles = [_role("2020-01", "2020-06", "a"), _role("2021-01", "2021-06", "b")]

    assert experience_from(roles, as_of="2026-12").months == 12


def test_years_round_down() -> None:
    found = experience_from([_role("2023-01", "2024-11")], as_of="2026-12")

    assert (found.months, found.years) == (23, 1)


def test_a_role_with_no_end_counts_its_start_month_only() -> None:
    assert experience_from([_role("2024-05", None)], as_of="2026-12").months == 1


def test_a_role_starting_after_as_of_counts_nothing() -> None:
    assert experience_from([_role("2027-03")], as_of="2026-12").months == 0


def test_no_roles_is_zero() -> None:
    assert experience_from([], as_of="2026-12") == Experience(months=0, as_of="2026-12")


@pytest.mark.parametrize("as_of", ["2026-13", "26-12", "2026-1", ""])
def test_a_malformed_as_of_is_refused(as_of: str) -> None:
    with pytest.raises(ValueError, match="as_of"):
        experience_from([_role("2023-01")], as_of=as_of)
