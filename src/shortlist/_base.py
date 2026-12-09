"""Shared building blocks for the typed document models."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, ValidationError

from shortlist.errors import Issue

Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]
YearMonth = Annotated[str, StringConstraints(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")]


class FrozenModel(BaseModel):
    """Immutable model that rejects unknown fields."""

    model_config = ConfigDict(frozen=True, extra="forbid")


def model_issues(error: ValidationError, code: str = "model") -> list[Issue]:
    """Convert a pydantic failure into issues with slash-separated paths."""
    return [
        Issue(code, "/".join(str(part) for part in detail["loc"]), detail["msg"])
        for detail in error.errors()
    ]
