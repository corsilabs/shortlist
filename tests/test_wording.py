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
