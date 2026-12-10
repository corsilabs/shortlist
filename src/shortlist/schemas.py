"""Access to the JSON Schemas in the repo's ``schemas/`` directory.

The schemas are the published contract for each document. This module is the
only place that knows where they live; when the package is bundled for Lambda
(M3) the lookup changes here and nowhere else.
"""

import json
from functools import cache
from pathlib import Path

from jsonschema import Draft202012Validator

from shortlist.errors import Issue

SCHEMA_DIR = Path(__file__).resolve().parents[2] / "schemas"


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
