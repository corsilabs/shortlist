"""Where ``shortlist.schemas`` finds the JSON Schemas, in the repository and in Lambda."""

from pathlib import Path

import pytest

from shortlist.schemas import SCHEMA_DIR, schema_dir


def _module(root: Path, *parts: str) -> Path:
    module = root.joinpath(*parts, "shortlist", "schemas.py")
    module.parent.mkdir(parents=True)
    module.write_text("", encoding="utf-8")
    return module


def test_the_repository_layout_finds_schemas_beside_src(tmp_path: Path) -> None:
    (tmp_path / "schemas").mkdir()
    assert schema_dir(_module(tmp_path, "src")) == tmp_path / "schemas"


def test_the_lambda_bundle_finds_schemas_beside_the_package(tmp_path: Path) -> None:
    # /var/task/shortlist/schemas.py with /var/task/schemas: two levels up would be /var/schemas.
    task = tmp_path / "task"
    (task / "schemas").mkdir(parents=True)
    assert schema_dir(_module(tmp_path, "task")) == task / "schemas"


def test_a_missing_schemas_folder_names_where_it_looked(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="no schemas folder found"):
        schema_dir(_module(tmp_path, "src"))


def test_this_checkout_resolves_to_the_repository_schemas() -> None:
    assert (SCHEMA_DIR / "fact_sheet.schema.json").is_file()
