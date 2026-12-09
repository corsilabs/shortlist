"""Hard check 12: rendering twice produces identical files.

Approval binds to a file hash, so a renderer that writes the time, a random
ID or anything else that varies between runs would make every approval
unverifiable.
"""

import hashlib
from collections.abc import Callable, Iterator, Mapping

from shortlist.errors import Issue, RenderError
from shortlist.rendering import RenderInput, render_docx, render_pdf
from shortlist.validation.results import CheckResult, result

Renderer = Callable[[RenderInput], bytes]

RENDERERS: Mapping[str, Renderer] = {"pdf": render_pdf, "docx": render_docx}


def check_stability(
    resume: RenderInput, renderers: Mapping[str, Renderer] = RENDERERS
) -> CheckResult:
    return result(12, _unstable(resume, renderers))


def _unstable(resume: RenderInput, renderers: Mapping[str, Renderer]) -> Iterator[Issue]:
    for name, render in renderers.items():
        try:
            first, second = _digest(render(resume)), _digest(render(resume))
        except RenderError:
            yield Issue("render-failed", name, "the renderer could not produce a file")
            continue
        if first != second:
            yield Issue("unstable-render", name, "two renders of the same input differ")


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
