"""Every hard check has at least one fixture that fails it, and only it.

Fixtures live in ``evals/fixtures/hard_checks`` so the eval suite (M6) can
reuse them. Each is a patch over a valid example; see the README there.
"""

import copy
import io
import itertools
import json
import struct
import zlib
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

import docx
import pytest
import typst
from docx.oxml import parse_xml
from docx.shared import Pt, RGBColor
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject

from shortlist.fact_sheet import FactSheet, load_fact_sheet
from shortlist.rendering import (
    RenderInput,
    canonical_json,
    lay_out,
    render_docx,
    render_pdf,
)
from shortlist.rendering.pdf import FIXED_TIMESTAMP, TEMPLATE
from shortlist.selection import Selection
from shortlist.validation import (
    CheckResult,
    RenderedFiles,
    Status,
    validate_files,
    validate_render_input,
    validate_selection,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURE_DIR = REPO_ROOT / "evals" / "fixtures" / "hard_checks"
FIXTURES = sorted(FIXTURE_DIR.glob("*.json"))
BASES = {
    "selection": REPO_ROOT / "templates" / "resume_selection.example.json",
    "render_input": REPO_ROOT / "templates" / "resume.example.json",
}
CHECKS_BUILT = set(range(1, 13))


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _step(container: Any, key: str) -> Any:
    return container[int(key)] if isinstance(container, list) else container[key]


def apply_patch(document: Any, fixture: dict[str, Any]) -> Any:
    """Return a copy of ``document`` with the fixture's ``set`` and ``delete`` applied."""
    patched = copy.deepcopy(document)
    for path, value in fixture.get("set", {}).items():
        *parents, last = path.split("/")
        target = patched
        for key in parents:
            target = _step(target, key)
        if isinstance(target, list):
            target[int(last)] = value
        else:
            target[last] = value
    for path in fixture.get("delete", []):
        *parents, last = path.split("/")
        target = patched
        for key in parents:
            target = _step(target, key)
        del target[int(last) if isinstance(target, list) else last]
    return patched


@pytest.fixture(scope="module")
def sheet() -> FactSheet:
    return load_fact_sheet(REPO_ROOT / "data" / "fact_sheet.example.yaml")


@pytest.fixture(scope="module")
def valid_selection(sheet: FactSheet) -> Selection:
    report = validate_selection(read_json(BASES["selection"]), sheet)
    assert report.selection is not None
    return report.selection


# --- tampering: breaking a rendered file the way a bad renderer or template would --------------
#
# The real renderers cannot produce a table, white text or an untagged PDF, so the fixtures
# for checks 9 to 12 name a way to damage a correctly rendered file.


def compile_pdf(source: str, resume: RenderInput, *, tags: bool = True) -> bytes:
    pdf = typst.compile(
        source.encode("utf-8"),
        format="pdf",
        sys_inputs={"layout": canonical_json(lay_out(resume)).decode("utf-8")},
        ignore_system_fonts=True,
        timestamp=FIXED_TIMESTAMP,
        pdf_tags=tags,
    )
    assert isinstance(pdf, bytes)
    return pdf


def rewritten_pdf(pdf: bytes, edit: Callable[[PdfWriter], None]) -> bytes:
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf)))
    edit(writer)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def strip_font_files(writer: PdfWriter) -> None:
    for page in writer.pages:
        for font in page["/Resources"]["/Font"].values():  # type: ignore[index]
            descendant = font.get_object()["/DescendantFonts"][0].get_object()
            descriptor = descendant["/FontDescriptor"].get_object()
            for key in ("/FontFile", "/FontFile2", "/FontFile3"):
                descriptor.pop(key, None)


def make_text_invisible(writer: PdfWriter) -> None:
    for page in writer.pages:
        contents = page.get_contents()
        assert contents is not None
        stream = DecodedStreamObject()
        stream.set_data(contents.get_data().replace(b"0 Tr", b"3 Tr"))
        page[NameObject("/Contents")] = writer._add_object(stream)


def tiny_png() -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    pixels = zlib.compress(b"\x00\x00\x00\x00")
    signature = b"\x89PNG\r\n\x1a\n"
    return signature + chunk(b"IHDR", header) + chunk(b"IDAT", pixels) + chunk(b"IEND", b"")


TEXT_BOX_XML = (
    '<w:pict xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:v="urn:schemas-microsoft-com:vml">'
    "<v:shape><v:textbox><w:txbxContent><w:p/></w:txbxContent></v:textbox></v:shape>"
    "</w:pict>"
)


def tamper_docx(data: bytes, step: Mapping[str, Any]) -> bytes:
    document = docx.Document(io.BytesIO(data))
    kind = step["kind"]
    if kind == "docx_prepend":
        document.paragraphs[0].insert_paragraph_before(step["text"])
    elif kind == "docx_replace":
        run = next(r for p in document.paragraphs for r in p.runs if step["old"] in r.text)
        run.text = run.text.replace(step["old"], step["new"], 1)
    elif kind == "docx_table":
        document.add_table(rows=1, cols=2)
    elif kind == "docx_image":
        document.add_picture(io.BytesIO(tiny_png()))
    elif kind == "docx_text_box":
        document.paragraphs[-1].add_run()._r.append(parse_xml(TEXT_BOX_XML))
    elif kind == "docx_header":
        document.sections[0].header.paragraphs[0].text = step["text"]
    elif kind == "docx_run":
        run = document.paragraphs[-1].add_run(step["text"])
        if "color" in step:
            run.font.color.rgb = RGBColor.from_string(step["color"])
        if "size" in step:
            run.font.size = Pt(step["size"])
        if step.get("hidden"):
            run.font.hidden = True
    elif kind == "docx_keywords":
        document.core_properties.keywords = step["text"]
    else:
        raise ValueError(f"unknown tamper step {kind!r}")
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def tamper_pdf(pdf: bytes, step: Mapping[str, Any], resume: RenderInput) -> bytes:
    kind = step["kind"]
    source = TEMPLATE.read_text(encoding="utf-8")
    if kind == "pdf_append":
        return compile_pdf(f"{source}\n{step['typst']}\n", resume)
    if kind == "pdf_replace":
        assert step["old"] in source, "the template no longer contains the text to replace"
        return compile_pdf(source.replace(step["old"], step["new"], 1), resume)
    if kind == "pdf_untagged":
        return compile_pdf(source, resume, tags=False)
    if kind == "pdf_strip_fonts":
        return rewritten_pdf(pdf, strip_font_files)
    if kind == "pdf_invisible":
        return rewritten_pdf(pdf, make_text_invisible)
    raise ValueError(f"unknown tamper step {kind!r}")


def clock_stamped(render: Callable[[RenderInput], bytes]) -> Callable[[RenderInput], bytes]:
    """A renderer that, like one embedding the current time, never repeats itself."""
    ticks = itertools.count()
    return lambda resume: render(resume) + str(next(ticks)).encode()


def run_file_checks(fixture: dict[str, Any]) -> list[CheckResult]:
    original = read_json(BASES["render_input"])
    rendered_from = RenderInput.model_validate(apply_patch(original, fixture))
    # "original": the files come from the patched input but are checked against the example,
    # as when a stale file is attached to a newer draft.
    expected = (
        RenderInput.model_validate(original)
        if fixture.get("expected") == "original"
        else rendered_from
    )
    pdf, word = render_pdf(rendered_from), render_docx(rendered_from)
    renderers: dict[str, Callable[[RenderInput], bytes]] = {
        "pdf": render_pdf,
        "docx": render_docx,
    }
    for step in fixture.get("tamper", []):
        if step["kind"] == "unstable_renderer":
            renderers["docx"] = clock_stamped(render_docx)
        elif step["kind"].startswith("docx_"):
            word = tamper_docx(word, step)
        else:
            pdf = tamper_pdf(pdf, step, rendered_from)
    return list(validate_files(RenderedFiles(pdf=pdf, docx=word), expected, renderers=renderers))


def run_history_check(fixture: dict[str, Any]) -> list[CheckResult]:
    example = read_json(BASES["render_input"])
    resume = RenderInput.model_validate(example)
    approved = [RenderInput.model_validate(item) for item in apply_patch([example], fixture)]
    files = RenderedFiles(pdf=render_pdf(resume), docx=render_docx(resume))
    return list(validate_files(files, resume, approved=approved))


def run_checks(
    fixture: dict[str, Any], sheet: FactSheet, selection: Selection
) -> list[CheckResult]:
    target = fixture["target"]
    if target == "files":
        return run_file_checks(fixture)
    if target == "approved_history":
        return run_history_check(fixture)
    patched = apply_patch(read_json(BASES[target]), fixture)
    if target == "selection":
        return list(validate_selection(patched, sheet).results)
    return list(validate_render_input(patched, selection, sheet))


# --- the valid examples pass ------------------------------------------------


def test_example_selection_passes_checks_1_3_4_5(sheet: FactSheet) -> None:
    report = validate_selection(read_json(BASES["selection"]), sheet)

    assert [(result.check, result.status) for result in report.results] == [
        (1, Status.PASSED),
        (3, Status.PASSED),
        (4, Status.PASSED),
        (5, Status.PASSED),
        (13, Status.PASSED),
    ]
    assert report.passed


def test_example_render_input_passes_checks_2_and_6(
    sheet: FactSheet, valid_selection: Selection
) -> None:
    results = validate_render_input(read_json(BASES["render_input"]), valid_selection, sheet)

    assert [(result.check, result.status) for result in results] == [
        (2, Status.PASSED),
        (6, Status.PASSED),
    ]


def test_example_files_pass_checks_7_to_12() -> None:
    example = read_json(BASES["render_input"])
    resume = RenderInput.model_validate(example)
    files = RenderedFiles(pdf=render_pdf(resume), docx=render_docx(resume))

    results = validate_files(files, resume, approved=[resume])

    assert [(result.check, result.status) for result in results] == [
        (check, Status.PASSED) for check in range(7, 13)
    ]


# --- each fixture fails exactly its own check -------------------------------


@pytest.mark.parametrize("path", FIXTURES, ids=lambda path: path.stem)
def test_fixture_fails_its_check_and_no_other(
    path: Path, sheet: FactSheet, valid_selection: Selection
) -> None:
    fixture = read_json(path)
    expected_check: int = fixture["expect"]["check"]

    results = run_checks(fixture, sheet, valid_selection)

    failed = {result.check: result for result in results if result.status is Status.FAILED}
    assert set(failed) == {expected_check}, [str(i) for r in failed.values() for i in r.issues]
    codes = sorted({issue.code for issue in failed[expected_check].issues})
    assert codes == fixture["expect"]["codes"]


def test_every_built_check_has_a_fixture() -> None:
    covered = {read_json(path)["expect"]["check"] for path in FIXTURES}

    assert covered == CHECKS_BUILT


def test_schema_failure_skips_the_checks_that_need_a_parsed_selection(sheet: FactSheet) -> None:
    report = validate_selection({"roles": []}, sheet)

    assert report.selection is None
    assert not report.passed
    assert [(result.check, result.status) for result in report.results] == [
        (1, Status.FAILED),
        (3, Status.SKIPPED),
        (4, Status.SKIPPED),
        (5, Status.SKIPPED),
        (13, Status.SKIPPED),
    ]
