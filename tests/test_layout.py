"""What the layout prints for projects, certifications and interests."""

from pathlib import Path

import pytest

from shortlist.rendering.layout import Kind, lay_out
from shortlist.rendering.render_input import RenderInput

REPO_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_RENDER_INPUT = REPO_ROOT / "templates" / "resume.example.json"
EN_DASH = chr(0x2013)
CERTIFICATION = (
    f"AWS Certified Solutions Architect {EN_DASH} Associate, Amazon Web Services, Apr 2023"
)


@pytest.fixture
def example() -> RenderInput:
    return RenderInput.model_validate_json(EXAMPLE_RENDER_INPUT.read_text(encoding="utf-8"))


def lines(resume: RenderInput) -> list[str]:
    return [block.line for block in lay_out(resume).blocks]


def sections(resume: RenderInput) -> list[str]:
    return [block.text for block in lay_out(resume).blocks if block.kind is Kind.SECTION]


def after(resume: RenderInput, heading: str) -> list[str]:
    """The lines under ``heading``, up to the next section."""
    blocks = lay_out(resume).blocks
    start = next(i for i, block in enumerate(blocks) if block.text == heading) + 1
    rest = blocks[start:]
    stop = next((i for i, block in enumerate(rest) if block.kind is Kind.SECTION), len(rest))
    return [block.line for block in rest[:stop]]


def test_certifications_and_interests_share_the_last_section(example: RenderInput) -> None:
    assert sections(example)[-2:] == ["PROJECTS", "CERTIFICATIONS & INTERESTS"]
    assert after(example, "CERTIFICATIONS & INTERESTS") == [
        f"Certifications: {CERTIFICATION}",
        "Interests: Trail running, Sourdough baking",
    ]


def test_several_certifications_print_on_one_line(example: RenderInput) -> None:
    second = example.certifications[0].model_copy(update={"name": "Other", "issued": None})
    resume = example.model_copy(update={"certifications": (*example.certifications, second)})
    line = after(resume, "CERTIFICATIONS & INTERESTS")[0]
    assert line.endswith("Amazon Web Services, Apr 2023; Other, Amazon Web Services")


def test_the_section_is_named_for_what_it_holds(example: RenderInput) -> None:
    only_interests = example.model_copy(update={"certifications": ()})
    assert sections(only_interests)[-1] == "INTERESTS"
    assert after(only_interests, "INTERESTS") == ["Trail running, Sourdough baking"]

    only_certifications = example.model_copy(update={"interests": ()})
    assert sections(only_certifications)[-1] == "CERTIFICATIONS"
    assert after(only_certifications, "CERTIFICATIONS") == [CERTIFICATION]


def test_a_project_prints_its_name_link_and_bullets_and_no_dates(example: RenderInput) -> None:
    project = example.projects[0]
    assert project.url is not None
    assert after(example, "PROJECTS") == [f"{project.name}, {project.url}", *project.bullets]
    assert "Dec 2026" not in "\n".join(lines(example))


def test_a_project_without_a_link_prints_its_name_alone(example: RenderInput) -> None:
    unpublished = example.projects[0].model_copy(update={"url": None})
    resume = example.model_copy(update={"projects": (unpublished,)})
    assert after(resume, "PROJECTS") == [unpublished.name, *unpublished.bullets]
