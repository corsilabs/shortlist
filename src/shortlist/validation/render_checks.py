"""Hard checks 2 and 6: the render input says exactly what the fact sheet says.

The resolver copies identity fields by code, so these checks should never fail
on its direct output. They exist because the render input is stored and passed
between steps (S3, the manifest, the renderers) before it is printed, and a
resume must not go out with a title, date, credential or contact detail that
differs from the fact sheet, whatever happened in between.
"""

from collections.abc import Iterator, Sequence

from pydantic import BaseModel, ValidationError

from shortlist._base import model_issues
from shortlist.errors import Issue
from shortlist.fact_sheet import FactSheet, FactSheetIndex
from shortlist.rendering import RenderInput, resolve
from shortlist.selection import Selection
from shortlist.validation.results import CheckResult, result, skipped


def validate_render_input(
    raw: object, selection: Selection, sheet: FactSheet
) -> tuple[CheckResult, CheckResult]:
    """Run hard checks 2 and 6 on a render input.

    ``selection`` must already have passed hard check 1.
    """
    try:
        actual = RenderInput.model_validate(raw)
    except ValidationError as error:
        return result(2, model_issues(error, code="render-shape")), skipped(6)

    expected = resolve(selection, FactSheetIndex.build(sheet))
    return (
        result(2, _role_identity(actual, expected)),
        result(6, _contact_and_credentials(actual, expected)),
    )


def _field_mismatches(
    code: str, path: str, actual: BaseModel, expected: BaseModel, fields: Sequence[str]
) -> Iterator[Issue]:
    # Messages name the field only. Values are personal data and stay out of logs.
    for field in fields:
        if getattr(actual, field) != getattr(expected, field):
            yield Issue(code, f"{path}/{field}", f"{field} differs from the fact sheet")


def _role_identity(actual: RenderInput, expected: RenderInput) -> Iterator[Issue]:
    """Check 2: employer, every title held there, location and dates match exactly."""
    if len(actual.roles) != len(expected.roles):
        yield Issue(
            "role-count", "roles", f"{len(actual.roles)} roles, expected {len(expected.roles)}"
        )
    for position, (got, want) in enumerate(zip(actual.roles, expected.roles, strict=False)):
        yield from _field_mismatches(
            "identity-mismatch",
            f"roles/{position}",
            got,
            want,
            ("employer", "location", "positions"),
        )
    if len(actual.projects) != len(expected.projects):
        yield Issue(
            "role-count",
            "projects",
            f"{len(actual.projects)} projects, expected {len(expected.projects)}",
        )
    for position, (got_project, want_project) in enumerate(
        zip(actual.projects, expected.projects, strict=False)
    ):
        yield from _field_mismatches(
            "identity-mismatch",
            f"projects/{position}",
            got_project,
            want_project,
            ("name", "url"),
        )


def _contact_and_credentials(actual: RenderInput, expected: RenderInput) -> Iterator[Issue]:
    """Check 6: contact, education, certifications, leadership and interests match exactly."""
    yield from _field_mismatches(
        "contact-mismatch",
        "basics",
        actual.basics,
        expected.basics,
        ("name", "headline", "email", "phone", "location", "links"),
    )
    if actual.education != expected.education:
        yield Issue("education-mismatch", "education", "education differs from the fact sheet")
    if actual.certifications != expected.certifications:
        yield Issue(
            "certification-mismatch", "certifications", "certifications differ from the fact sheet"
        )
    if actual.interests != expected.interests:
        yield Issue("interests-mismatch", "interests", "interests differ from the fact sheet")
    if actual.leadership != expected.leadership:
        yield Issue("leadership-mismatch", "leadership", "leadership differs from the fact sheet")
