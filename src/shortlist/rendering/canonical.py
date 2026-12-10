"""Canonical JSON: the one byte sequence that stands for a document.

Sorted keys, UTF-8, no insignificant whitespace. Hashes and renderers read
this form, so two equal documents always produce equal bytes.
"""

import json

from pydantic import BaseModel


def canonical_json(document: BaseModel) -> bytes:
    return json.dumps(
        document.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
