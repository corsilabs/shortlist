"""Hard checks 7 to 12 beyond what the fixtures cover: allowed cases and edge cases."""

import io
from pathlib import Path

import docx
import pytest
from docx.enum.style import WD_STYLE_TYPE
from docx.shared import RGBColor

from shortlist.rendering import RenderInput, render_docx, render_pdf
from shortlist.validation import (
    CheckResult,
    RenderedFiles,
    Status,
    check_history,
    similarity,
    validate_files,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def resume() -> RenderInput:
    path = REPO_ROOT / "templates" / "resume.example.json"
    return RenderInput.model_validate_json(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def files(resume: RenderInput) -> RenderedFiles:
    return RenderedFiles(pdf=render_pdf(resume), docx=render_docx(resume))


def with_position(resume: RenderInput, role: int, position: int, **changes: str) -> RenderInput:
    raw = resume.model_dump(mode="json")
    raw["roles"][role]["positions"][position].update(changes)
    return RenderInput.model_validate(raw)


def by_check(results: tuple[CheckResult, ...]) -> dict[int, CheckResult]:
    return {result.check: result for result in results}


# --- check 7 ----------------------------------------------------------------------------------


def test_no_approved_history_passes(resume: RenderInput) -> None:
    assert check_history(resume, []).status is Status.PASSED


def test_a_job_that_was_current_when_approved_may_have_ended(resume: RenderInput) -> None:
    ended = with_position(resume, 0, 0, dates="Jul 2023 - Mar 2027")

    assert check_history(ended, [resume]).status is Status.PASSED


def test_an_ended_job_may_not_become_current_again(resume: RenderInput) -> None:
    reopened = with_position(resume, 1, 0, dates="Jun 2019 - Present")

    assert check_history(reopened, [resume]).status is Status.FAILED


def test_a_new_title_may_be_added_to_an_employer(resume: RenderInput) -> None:
    raw = resume.model_dump(mode="json")
    raw["roles"][0]["positions"].insert(
        0, {"title": "Principal Solutions Engineer", "dates": "Apr 2027 - Present"}
    )
    raw["roles"][0]["positions"][1]["dates"] = "Jul 2023 - Mar 2027"
    promoted = RenderInput.model_validate(raw)

    assert check_history(promoted, [resume]).status is Status.PASSED


def test_an_employer_left_off_this_resume_is_not_compared(resume: RenderInput) -> None:
    one_employer = resume.model_copy(update={"roles": resume.roles[:1]})
    earlier = with_position(resume, 1, 0, title="Staff Engineer")

    assert check_history(one_employer, [earlier]).status is Status.PASSED


def test_every_approved_version_is_compared_and_values_stay_out_of_messages(
    resume: RenderInput,
) -> None:
    renamed = with_position(resume, 0, 1, title="Associate Solutions Engineer")

    outcome = check_history(resume, [resume, renamed, renamed])

    assert [(issue.code, issue.path) for issue in outcome.issues] == [
        ("history-rewritten", "roles/0/positions")
    ]
    assert "Associate" not in outcome.issues[0].message


# --- check 8 ----------------------------------------------------------------------------------


def test_page_limit_is_configurable(resume: RenderInput, files: RenderedFiles) -> None:
    assert by_check(validate_files(files, resume, max_pages=0))[8].status is Status.FAILED
    assert by_check(validate_files(files, resume, max_pages=2))[8].status is Status.PASSED


# --- check 9 ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("expected", "actual", "score"),
    [
        ("one two three four", "one two three four", 1.0),
        ("one two three four", "one  two\nthree\tfour", 1.0),
        ("cut support-ticket time", "cut support-\nticket time", 1.0),
        ("Led a pilot", "\u2022 Led a pilot", 1.0),
        ("one two three four", "one two three", 6 / 7),
        ("one two three four", "four three two one", 0.25),
        ("one two", "", 0.0),
    ],
)
def test_similarity_is_a_token_ratio(expected: str, actual: str, score: float) -> None:
    assert similarity(expected, actual) == pytest.approx(score)


def test_a_file_that_cannot_be_opened_fails_check_9_and_skips_the_rest(
    resume: RenderInput, files: RenderedFiles
) -> None:
    broken = RenderedFiles(pdf=b"not a pdf", docx=files.docx)

    results = by_check(validate_files(broken, resume))

    assert [issue.code for issue in results[9].issues] == ["unreadable-file"]
    assert results[9].issues[0].path == "pdf"
    assert [results[check].status for check in (8, 10, 11)] == [Status.SKIPPED] * 3
    assert results[12].status is Status.PASSED


# --- check 11 ---------------------------------------------------------------------------------


def test_white_text_set_through_a_character_style_is_found(
    resume: RenderInput, files: RenderedFiles
) -> None:
    document = docx.Document(io.BytesIO(files.docx))
    ghost = document.styles.add_style("Ghost", WD_STYLE_TYPE.CHARACTER)
    ghost.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    document.paragraphs[-1].add_run(" Kubernetes", style="Ghost")
    out = io.BytesIO()
    document.save(out)

    results = by_check(validate_files(RenderedFiles(pdf=files.pdf, docx=out.getvalue()), resume))

    assert [issue.code for issue in results[11].issues] == ["light-text"]


def test_whitespace_in_a_light_colour_is_not_hidden_text(
    resume: RenderInput, files: RenderedFiles
) -> None:
    document = docx.Document(io.BytesIO(files.docx))
    document.paragraphs[-1].add_run("   ").font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    out = io.BytesIO()
    document.save(out)

    results = by_check(validate_files(RenderedFiles(pdf=files.pdf, docx=out.getvalue()), resume))

    assert results[11].status is Status.PASSED
