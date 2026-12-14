"""Boundaries between packages, enforced so encapsulation cannot erode quietly.

Discovery polls public job boards. It must not reach into resume rendering,
validation or tailoring: those hold the owner's facts and the model calls.

The screen and the model boundary depend on nothing but themselves, so either
can be swapped (Bedrock for the Claude API) without touching a caller. Scoring
reads postings, the fact sheet, the screen and the model boundary; it must not
reach into tailoring, rendering, validation or the report.

The migrations ship alone as a Lambda (D36), so they may import only themselves.
Intake is the scheduled run (D37): it joins discovery to the screen and the
scorer, and stays out of tailoring, rendering, validation and the report too.
"""

import ast
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src" / "shortlist"

SHARED = ("shortlist._base", "shortlist.canonical", "shortlist.errors")

# What each package may import from this project. Anything else is a new
# dependency to decide on, not to add by accident.
MAY_IMPORT: dict[str, tuple[str, ...]] = {
    "discovery": (*SHARED, "shortlist.discovery"),
    "evals": (
        *SHARED,
        "shortlist.evals",
        "shortlist.discovery.models",
        "shortlist.fact_sheet",
        "shortlist.llm",
        "shortlist.scoring",
        "shortlist.screening",
    ),
    "llm": (*SHARED, "shortlist.llm"),
    "migrations": ("shortlist.migrations",),
    "screening": (*SHARED, "shortlist.screening"),
    "scoring": (
        *SHARED,
        "shortlist.scoring",
        "shortlist.discovery.models",
        "shortlist.fact_sheet",
        "shortlist.llm",
        "shortlist.screening",
    ),
    "intake": (
        *SHARED,
        "shortlist.intake",
        "shortlist.discovery",
        "shortlist.llm",
        "shortlist.scoring",
        "shortlist.screening",
    ),
}


def project_imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module)
        elif isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
    return {name for name in found if name == "shortlist" or name.startswith("shortlist.")}


def allowed(module: str, permitted: tuple[str, ...]) -> bool:
    return any(module == ok or module.startswith(f"{ok}.") for ok in permitted)


@pytest.mark.parametrize("package", sorted(MAY_IMPORT))
def test_package_imports_only_what_it_is_allowed(package: str) -> None:
    files = sorted((SRC / package).rglob("*.py"))
    assert files, f"{package} package not found"
    violations = {
        f"{path.relative_to(SRC)} imports {module}"
        for path in files
        for module in project_imports(path)
        if not allowed(module, MAY_IMPORT[package])
    }
    assert not violations, sorted(violations)


def test_the_model_boundary_is_shared_not_owned_by_tailoring() -> None:
    assert (SRC / "llm" / "claude_api.py").is_file()
    assert not (SRC / "tailoring" / "claude_api.py").exists()
    assert not (SRC / "tailoring" / "model.py").exists()


def test_canonical_json_is_shared_not_owned_by_rendering() -> None:
    assert (SRC / "canonical.py").is_file()
    assert not (SRC / "rendering" / "canonical.py").exists()
