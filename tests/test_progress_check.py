"""The pull-request rule: update AGENTS.md section 7, or say in the PR why progress is unchanged."""

import pytest

from progress_check import progress_section, verdict

BASE = """# Brief

## 6. Conventions

Rules.

## 7. Where we are, and what to build next

**As of 2026-12-14.** M2 in progress.

## 8. Ask first

Merging.
"""


def _head(new_status: str) -> str:
    return BASE.replace("**As of 2026-12-14.** M2 in progress.", new_status)


def test_the_section_runs_from_its_heading_to_the_next() -> None:
    section = progress_section(BASE)

    assert section.startswith("## 7.")
    assert "M2 in progress" in section
    assert "## 8." not in section
    assert "Conventions" not in section


def test_a_missing_section_is_empty() -> None:
    assert progress_section("# Brief\n\n## 6. Conventions\n") == ""


def test_an_updated_section_passes() -> None:
    ok, message = verdict(BASE, _head("**As of 2026-12-15.** Eval set built."), "", "owner")

    assert ok
    assert "updated" in message


def test_an_unchanged_section_with_no_note_fails() -> None:
    ok, message = verdict(BASE, BASE, "## What changed\n\nA fix.", "owner")

    assert not ok
    assert "Progress: no change" in message


def test_editing_another_section_does_not_count() -> None:
    head = BASE.replace("Rules.", "Rules, reworded.")

    ok, _ = verdict(BASE, head, "", "owner")

    assert not ok


@pytest.mark.parametrize(
    "body",
    [
        "Progress: no change - typo fix in a docstring",
        "## Progress\n\nprogress: No change: dependency bump for a dev tool",
        "Progress: no change — renamed a test helper",
    ],
)
def test_a_no_change_note_with_a_reason_passes(body: str) -> None:
    ok, message = verdict(BASE, BASE, body, "owner")

    assert ok
    assert "no change" in message


@pytest.mark.parametrize(
    "body",
    [
        "Progress: no change",
        "Progress: no change - ok",
        "We made no progress change here.",
        "<!-- Progress: no change - copied from the template comment -->",
    ],
)
def test_a_note_without_a_real_reason_fails(body: str) -> None:
    ok, _ = verdict(BASE, BASE, body, "owner")

    assert not ok


def test_dependabot_is_exempt() -> None:
    ok, message = verdict(BASE, BASE, "", "dependabot[bot]")

    assert ok
    assert "Dependabot" in message


def test_another_bot_is_not_exempt() -> None:
    ok, _ = verdict(BASE, BASE, "", "some-other[bot]")

    assert not ok
