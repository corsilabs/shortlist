"""Shared fixtures. Tests use only the committed, fictional example data."""

from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_FACT_SHEET = REPO_ROOT / "data" / "fact_sheet.example.yaml"


@pytest.fixture
def example_path() -> Path:
    return EXAMPLE_FACT_SHEET


@pytest.fixture
def example_raw() -> dict[str, Any]:
    """A fresh, mutable copy of the example fact sheet for each test."""
    raw: dict[str, Any] = yaml.safe_load(EXAMPLE_FACT_SHEET.read_text(encoding="utf-8"))
    return raw
