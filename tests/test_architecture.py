"""Boundaries between packages, enforced so encapsulation cannot erode quietly.

Discovery polls public job boards. It must not reach into resume rendering,
validation or tailoring: those hold the owner's facts and the model calls.
"""

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src" / "shortlist"

# What discovery may import from this project. Anything else is a new
# dependency to decide on, not to add by accident.
DISCOVERY_MAY_IMPORT = ("shortlist._base", "shortlist.canonical", "shortlist.discovery")


def project_imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module)
        elif isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
    return {name for name in found if name == "shortlist" or name.startswith("shortlist.")}


def allowed(module: str) -> bool:
    return any(module == ok or module.startswith(f"{ok}.") for ok in DISCOVERY_MAY_IMPORT)


def test_discovery_imports_only_shared_modules_and_itself() -> None:
    files = sorted((SRC / "discovery").rglob("*.py"))
    assert files, "discovery package not found"
    violations = {
        f"{path.relative_to(SRC)} imports {module}"
        for path in files
        for module in project_imports(path)
        if not allowed(module)
    }
    assert not violations, sorted(violations)


def test_canonical_json_is_shared_not_owned_by_rendering() -> None:
    assert (SRC / "canonical.py").is_file()
    assert not (SRC / "rendering" / "canonical.py").exists()
