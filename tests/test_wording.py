"""Properties of the wording rules that hold for any fact sheet."""

from pathlib import Path

from shortlist.fact_sheet import FactSheetIndex, load_fact_sheet
from shortlist.validation.wording import check_wording


def test_a_fact_restated_word_for_word_always_passes(example_path: Path) -> None:
    # If the canonical text failed its own rules, no rephrase could ever pass.
    sheet = load_fact_sheet(example_path)
    index = FactSheetIndex.build(sheet)

    issues = [
        issue
        for _, fact in sheet.iter_facts()
        for issue in check_wording(
            fact.text, [fact], index, path=fact.id, require_metrics=True, flag_new_terms=True
        )
    ]

    assert issues == []


def test_alias_containing_another_skills_name_is_not_a_borrowed_skill(example_path: Path) -> None:
    # "AWS Lambda" on a Lambda-only fact must not count as a mention of "AWS".
    sheet = load_fact_sheet(example_path)
    index = FactSheetIndex.build(sheet)
    fact = index.facts["tessel-pipeline"].model_copy(update={"skills": ("lambda", "python")})

    issues = list(
        check_wording(
            "Built an event pipeline on AWS Lambda and SQS processing 2 million events a day.",
            [fact],
            index,
            path="x",
            require_metrics=True,
            flag_new_terms=True,
        )
    )

    assert issues == []


def _summary_issues(example_path: Path, text: str) -> list[str]:
    sheet = load_fact_sheet(example_path)
    index = FactSheetIndex.build(sheet)
    fact = index.facts["northwind-onboarding"]  # "... from 9 days to 2."
    issues = check_wording(
        text, [fact], index, path="summary", require_metrics=False, flag_new_terms=False
    )
    return [issue.code for issue in issues]


def test_a_number_joined_to_a_word_counts_as_the_facts_number(example_path: Path) -> None:
    assert _summary_issues(example_path, "Cut a 9-day deployment to 2.") == []


def test_a_joined_number_that_is_not_in_the_fact_is_still_rejected(example_path: Path) -> None:
    assert _summary_issues(example_path, "Cut an 8-day deployment to 2.") == ["number-added"]


def test_two_numbers_joined_together_must_appear_that_way_in_the_fact(example_path: Path) -> None:
    # "9-2" is made only of the fact's numbers but says something the fact does not.
    assert _summary_issues(example_path, "Cut deployment 9-2 for customers.") == ["number-added"]
