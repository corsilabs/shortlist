"""The comparison report: the diff against the base resume and keyword coverage."""

import json
from pathlib import Path
from typing import Any

import pytest

from shortlist.fact_sheet import FactSheetIndex, load_fact_sheet
from shortlist.report import (
    SkillDiff,
    build_report,
    clean_keywords,
    diff_resume,
    keyword_report,
    known_terms_in,
    to_markdown,
    word_changes,
)
from shortlist.selection import Selection

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"


@pytest.fixture
def index(example_path: Path) -> FactSheetIndex:
    return FactSheetIndex.build(load_fact_sheet(example_path))


def _raw(name: str) -> dict[str, Any]:
    raw: dict[str, Any] = json.loads((TEMPLATES / name).read_text(encoding="utf-8"))
    return raw


@pytest.fixture
def tailored() -> Selection:
    return Selection.model_validate(_raw("resume_selection.example.json"))


@pytest.fixture
def base() -> Selection:
    return Selection.model_validate(_raw("resume_selection.base.example.json"))


# --- diff ---------------------------------------------------------------------------------


def test_a_selection_compared_with_itself_has_no_changes(
    tailored: Selection, index: FactSheetIndex
) -> None:
    comparison = diff_resume(tailored, index, tailored).base

    assert comparison is not None
    assert not comparison.headline_changed
    assert not comparison.summary_changed
    assert comparison.blocks == ()
    assert comparison.sections == ()
    assert comparison.skills == SkillDiff()


def test_no_base_means_no_comparison_but_rephrases_are_still_reported(
    tailored: Selection, index: FactSheetIndex
) -> None:
    diff = diff_resume(tailored, index)

    assert diff.base is None
    assert [rephrase.fact_id for rephrase in diff.rephrases] == ["northwind-rag-pilot"]


def test_example_diff_against_the_example_base(
    tailored: Selection, base: Selection, index: FactSheetIndex
) -> None:
    comparison = diff_resume(tailored, index, base).base

    assert comparison is not None
    assert (comparison.base_headline_id, comparison.tailored_headline_id) == ("solutions", "fde")
    assert comparison.summary_changed

    blocks = {block.name: block for block in comparison.blocks}
    assert list(blocks) == ["Northwind Systems", "Tessel Labs", "Job application agent"]
    assert blocks["Northwind Systems"].added == ("northwind-workshops",)
    assert blocks["Northwind Systems"].removed == ()
    assert len(blocks["Northwind Systems"].moved) == 1
    assert len(blocks["Tessel Labs"].moved) == 1
    assert blocks["Job application agent"].status == "added"
    assert blocks["Job application agent"].added == ("job-agent-arch",)

    assert comparison.skills.added == ("step-functions", "communication")
    assert comparison.skills.removed == ()
    assert [(r.skill_id, r.base, r.tailored) for r in comparison.skills.renamed] == [
        ("rag", "Retrieval-augmented generation", "RAG")
    ]
    assert [(s.section, s.added, s.removed) for s in comparison.sections] == [
        ("interests", ("sourdough",), ("chess",))
    ]


def test_dropped_block_is_reported_with_its_bullets(
    tailored: Selection, base: Selection, index: FactSheetIndex
) -> None:
    comparison = diff_resume(base, index, tailored).base

    assert comparison is not None
    dropped = [block for block in comparison.blocks if block.status == "removed"]
    assert [(block.kind, block.removed) for block in dropped] == [("project", ("job-agent-arch",))]


def test_an_employer_named_by_a_different_role_is_the_same_block(
    tailored: Selection, index: FactSheetIndex
) -> None:
    raw = _raw("resume_selection.example.json")
    raw["roles"][0]["role_id"] = "northwind-se"
    renamed = Selection.model_validate(raw)

    comparison = diff_resume(renamed, index, tailored).base

    assert comparison is not None
    assert comparison.blocks == ()


def test_only_the_bullet_that_changed_place_is_reported_as_moved(index: FactSheetIndex) -> None:
    def selection(order: list[str]) -> Selection:
        raw = _raw("resume_selection.example.json")
        raw["roles"][0]["bullets"] = [{"fact_id": fact_id} for fact_id in order]
        return Selection.model_validate(raw)

    before = selection(["northwind-rag-pilot", "northwind-onboarding", "northwind-workshops"])
    after = selection(["northwind-workshops", "northwind-rag-pilot", "northwind-onboarding"])

    comparison = diff_resume(after, index, before).base

    assert comparison is not None
    assert [block.moved for block in comparison.blocks] == [("northwind-workshops",)]


def test_word_changes_rebuild_both_texts() -> None:
    before = "Led a 6-week retrieval-augmented generation pilot on AWS"
    after = "Led a 6-week RAG pilot on Amazon Bedrock"

    changes = word_changes(before, after)

    kept_or_removed = " ".join(c.text for c in changes if c.op in ("same", "removed"))
    kept_or_added = " ".join(c.text for c in changes if c.op in ("same", "added"))
    assert kept_or_removed == before
    assert kept_or_added == after
    assert {c.op for c in changes} == {"same", "removed", "added"}


# --- keywords -----------------------------------------------------------------------------


def _keyword_report(
    keywords: list[str], selection: Selection, index: FactSheetIndex
) -> dict[str, list[str]]:
    report = build_report(selection, index, keywords=keywords).keywords
    assert report is not None
    return report.for_manifest()


def test_example_keywords_fall_into_three_groups(
    tailored: Selection, index: FactSheetIndex
) -> None:
    keywords = (TEMPLATES / "posting_keywords.example.txt").read_text(encoding="utf-8").splitlines()

    assert _keyword_report(keywords, tailored, index) == {
        "covered": ["Amazon Bedrock", "RAG", "Python", "SQS"],
        "available_unused": ["Postgres", "IaC"],
        "gaps": ["Kubernetes", "SOC 2"],
    }


def test_a_skill_shown_under_another_name_says_which(
    tailored: Selection, index: FactSheetIndex
) -> None:
    report = build_report(tailored, index, keywords=["Postgres"]).keywords

    assert report is not None
    (keyword,) = report.available_unused
    assert (keyword.skill_id, keyword.shown_as, keyword.fact_ids) == (
        "postgresql",
        "PostgreSQL",
        (),
    )


def test_unused_facts_that_could_cover_a_term_are_named(index: FactSheetIndex) -> None:
    raw = _raw("resume_selection.example.json")
    raw["roles"][1]["bullets"] = [{"fact_id": "tessel-pipeline"}]
    raw["skills"] = [skill for skill in raw["skills"] if skill["skill_id"] != "postgresql"]
    selection = Selection.model_validate(raw)

    report = build_report(selection, index, keywords=["Postgres", "caching"]).keywords

    assert report is not None
    by_term = {keyword.term: keyword for keyword in report.available_unused}
    assert by_term["Postgres"].shown_as is None
    assert by_term["Postgres"].fact_ids == ("tessel-latency",)
    assert by_term["caching"].skill_id is None
    assert by_term["caching"].fact_ids == ("tessel-latency",)
    assert report.gaps == ()


def test_matching_is_whole_term_and_ignores_case(
    tailored: Selection, index: FactSheetIndex
) -> None:
    groups = _keyword_report(["python", "Pyth", "Bed"], tailored, index)

    assert groups["covered"] == ["python"]
    assert groups["gaps"] == ["Pyth", "Bed"]


def test_a_gap_never_changes_the_resume(tailored: Selection, index: FactSheetIndex) -> None:
    before = tailored.model_dump_json()

    keyword_report(["Kubernetes"], tailored, index, resume_text="")

    assert tailored.model_dump_json() == before


def test_keywords_are_cleaned_as_untrusted_text() -> None:
    raw = ["  Python ", "python", "", "Go\x1b[31m", "two   words", "x" * 81]

    assert clean_keywords(raw) == ("Python", "Go [31m", "two words")


def test_known_terms_prefer_the_longer_name(index: FactSheetIndex) -> None:
    posting = "You will build on AWS Lambda and Postgres. Kubernetes is a plus."

    assert known_terms_in(posting, index) == ("AWS Lambda", "Postgres")


# --- readable form ------------------------------------------------------------------------


def test_markdown_covers_every_part_of_the_report(
    tailored: Selection, base: Selection, index: FactSheetIndex
) -> None:
    report = build_report(tailored, index, base=base, keywords=["Python", "IaC", "Kubernetes"])

    text = to_markdown(report, index)

    assert "- Headline: Solutions Engineer, Cloud and AI → Forward Deployed Engineer" in text
    assert "### Job application agent (new section)" in text
    assert "- Added `northwind-workshops`: Ran 20+ technical workshops" in text
    assert "~~retrieval-augmented generation~~ **RAG**" in text
    assert "- `IaC` (the resume says Terraform)" in text
    assert "### Gaps (not in your fact sheet; never added) (1)" in text


def test_markdown_keeps_a_posting_term_inside_a_code_span(
    tailored: Selection, index: FactSheetIndex
) -> None:
    report = build_report(tailored, index, keywords=["`# Heading"])

    assert "- `'# Heading`" in to_markdown(report, index)


def test_an_interest_never_covers_a_posting_term(
    tailored: Selection, index: FactSheetIndex
) -> None:
    """A posting's "Go" is a language; "Go Gators" on the interests line is not."""
    assert "sourdough" in tailored.interest_ids
    groups = _keyword_report(["Sourdough"], tailored, index)
    assert groups["covered"] == []
    assert groups["gaps"] == ["Sourdough"]


def test_a_very_short_term_must_match_in_the_posting_s_case(
    tailored: Selection, index: FactSheetIndex
) -> None:
    """ "Go" the language is not the "go" in "go-live"."""
    in_prose = keyword_report(["Go"], tailored, index, resume_text="Supported the go-live.")
    assert [keyword.term for keyword in in_prose.gaps] == ["Go"]

    named = keyword_report(["Go"], tailored, index, resume_text="Services written in Go.")
    assert [keyword.term for keyword in named.covered] == ["Go"]


def test_a_hyphen_and_a_space_are_the_same_spelling(
    tailored: Selection, index: FactSheetIndex
) -> None:
    """A recruiter searching "proofs of concept" finds "proofs-of-concept", and the reverse."""
    text = "Built proofs-of-concept and ran event driven pipelines."
    report = keyword_report(
        ["proofs of concept", "event-driven", "proof of concept"], tailored, index, text
    )
    assert [keyword.term for keyword in report.covered] == ["proofs of concept", "event-driven"]
    assert [keyword.term for keyword in report.gaps] == ["proof of concept"]
