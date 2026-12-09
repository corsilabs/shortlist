"""The comparison report: changes against the base resume, and keyword coverage."""

from shortlist.report.diff import (
    BaseComparison,
    BlockDiff,
    Rephrase,
    ResumeDiff,
    SkillDiff,
    WordChange,
    diff_resume,
    word_changes,
)
from shortlist.report.document import Report, build_report, to_markdown
from shortlist.report.keywords import (
    Keyword,
    KeywordReport,
    clean_keywords,
    keyword_report,
    known_terms_in,
)

__all__ = [
    "BaseComparison",
    "BlockDiff",
    "Keyword",
    "KeywordReport",
    "Rephrase",
    "Report",
    "ResumeDiff",
    "SkillDiff",
    "WordChange",
    "build_report",
    "clean_keywords",
    "diff_resume",
    "keyword_report",
    "known_terms_in",
    "to_markdown",
    "word_changes",
]
