"""Access to the JSON Schemas in the repo's ``schemas/`` directory.

The schemas are the published contract for each document. This module is the
only place that knows where they live. In the repository they sit beside
``src/``, two levels above this file; in the Lambda bundle (``IntakeStack``)
they sit beside the ``shortlist`` package, one level above it.
"""

import json
from functools import cache
from pathlib import Path

from jsonschema import Draft202012Validator

from shortlist.errors import Issue


def schema_dir(module_file: Path) -> Path:
    """The ``schemas/`` folder for a copy of this module at ``module_file``.

    The Lambda bundle's layout (``<root>/shortlist/schemas.py`` beside
    ``<root>/schemas``) is tried first, then the repository's
    (``<repo>/src/shortlist/schemas.py`` and ``<repo>/schemas``).
    """
    package = module_file.resolve().parent
    candidates = (package.parent / "schemas", package.parent.parent / "schemas")
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    searched = ", ".join(str(candidate) for candidate in candidates)
    raise FileNotFoundError(f"no schemas folder found; looked in {searched}")


SCHEMA_DIR = schema_dir(Path(__file__))


@cache
def validator_for(name: str) -> Draft202012Validator:
    """Return a validator for ``schemas/<name>.schema.json``."""
    schema = json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def schema_issues(name: str, document: object) -> list[Issue]:
    """Validate ``document`` against a schema, returning issues in path order."""
    errors = sorted(
        validator_for(name).iter_errors(document),
        key=lambda error: [str(part) for part in error.absolute_path],
    )
    return [
        Issue("schema", "/".join(str(part) for part in error.absolute_path), error.message)
        for error in errors
    ]
