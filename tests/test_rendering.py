"""The DOCX and PDF renderers: same content, parser-safe layout, byte-stable output."""

import io
import json
import zipfile
from pathlib import Path

import docx
import pytest
from pypdf import PdfReader

from shortlist.rendering import (
    RenderInput,
    canonical_json,
    render_docx,
    render_pdf,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_RENDER_INPUT = REPO_ROOT / "templates" / "resume.example.json"


@pytest.fixture(scope="module")
def example() -> RenderInput:
    return RenderInput.model_validate_json(EXAMPLE_RENDER_INPUT.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def minimal() -> RenderInput:
    """Only the required fields: no headline, phone, links, projects or certifications."""
    return RenderInput.model_validate(
        {
            "basics": {"name": "Sam Poe", "email": "sam@example.com", "location": "Remote"},
            "summary": ["Engineer."],
            "roles": [
                {
                    "employer": "Initech",
                    "positions": [{"title": "Engineer"}],
                    "bullets": ["Shipped it."],
                }
            ],
            "skills": [{"category": "Languages", "items": ["Python"]}],
        }
    )


@pytest.fixture(scope="module")
def example_pdf(example: RenderInput) -> bytes:
    return render_pdf(example)


@pytest.fixture(scope="module")
def example_docx(example: RenderInput) -> bytes:
    return render_docx(example)


def pdf_text(data: bytes) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(data)).pages)


def docx_text(data: bytes) -> str:
    return "\n".join(p.text for p in docx.Document(io.BytesIO(data)).paragraphs)


def squash(text: str) -> str:
    """Drop whitespace and bullet glyphs, which differ between the two formats."""
    return "".join(text.replace("•", "").split())


# --- canonical JSON ---------------------------------------------------------------------------


def test_canonical_json_is_sorted_compact_utf8(example: RenderInput) -> None:
    encoded = canonical_json(example)
    decoded = json.loads(encoded)
    assert encoded == json.dumps(
        decoded, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    en_dash = chr(0x2013)  # in the certification name; must not be escaped
    assert en_dash.encode() in encoded


def test_canonical_json_round_trips(example: RenderInput) -> None:
    assert RenderInput.model_validate_json(canonical_json(example)) == example


# --- PDF --------------------------------------------------------------------------------------


def test_pdf_is_byte_stable(example: RenderInput, example_pdf: bytes) -> None:
    assert example_pdf.startswith(b"%PDF-")
    assert render_pdf(example) == example_pdf


def test_pdf_example_fits_one_page(example_pdf: bytes) -> None:
    assert len(PdfReader(io.BytesIO(example_pdf)).pages) == 1


def test_pdf_starts_with_name_and_email(example: RenderInput, example_pdf: bytes) -> None:
    opening = pdf_text(example_pdf)[:300]
    assert example.basics.name in opening
    assert example.basics.email in opening


def test_pdf_metadata_is_fixed_and_carries_no_keywords(example_pdf: bytes) -> None:
    metadata = PdfReader(io.BytesIO(example_pdf)).metadata
    assert metadata is not None
    assert metadata.get("/CreationDate") == "D:20000101000000Z"
    assert "/Keywords" not in metadata
    assert "/Subject" not in metadata


def test_pdf_has_no_extraction_artifacts(example_pdf: bytes) -> None:
    text = pdf_text(example_pdf)
    assert "�" not in text
    assert "(cid:" not in text


def test_pdf_prints_markup_characters_literally(minimal: RenderInput) -> None:
    """Model-written text is data to the template, never Typst markup or code."""
    hostile = '#import "x.typ" and *bold* _em_ $x$ `raw` <label> @ref \\ [a] // c'
    tricky = minimal.model_copy(update={"summary": (hostile,)})
    assert squash(hostile) in squash(pdf_text(render_pdf(tricky)))


def test_pdf_never_breaks_a_line_inside_a_hyphenated_word(minimal: RenderInput) -> None:
    """A parser that rejoins lines reads ``labor-`` + ``management`` as ``labormanagement``."""
    compounds = " ".join(["labor-management", "end-to-end", "AWS-native"] * 30)
    wrapped = minimal.model_copy(update={"summary": (compounds,)})
    text = pdf_text(render_pdf(wrapped))
    assert "-\n" not in text
    assert squash(compounds) in squash(text)


# --- DOCX -------------------------------------------------------------------------------------


def test_docx_is_byte_stable(example: RenderInput, example_docx: bytes) -> None:
    assert render_docx(example) == example_docx


def test_docx_zip_entries_have_fixed_timestamps(example_docx: bytes) -> None:
    with zipfile.ZipFile(io.BytesIO(example_docx)) as archive:
        assert {info.date_time for info in archive.infolist()} == {(1980, 1, 1, 0, 0, 0)}


def test_docx_properties_are_fixed_and_carry_no_keywords(
    example: RenderInput, example_docx: bytes
) -> None:
    properties = docx.Document(io.BytesIO(example_docx)).core_properties
    assert properties.author == example.basics.name
    assert properties.title == f"{example.basics.name} - Resume"
    assert properties.created.year == 2000
    assert properties.modified == properties.created
    assert properties.keywords == ""
    assert properties.comments == ""
    assert properties.subject == ""


def test_docx_layout_is_parser_safe(example_docx: bytes) -> None:
    document = docx.Document(io.BytesIO(example_docx))
    assert document.tables == []
    assert len(document.inline_shapes) == 0
    for section in document.sections:
        assert not any(p.text for p in section.header.paragraphs)
        assert not any(p.text for p in section.footer.paragraphs)
    with zipfile.ZipFile(io.BytesIO(example_docx)) as archive:
        names = archive.namelist()
        body = archive.read("word/document.xml").decode("utf-8")
        package_rels = archive.read("_rels/.rels").decode("utf-8")
    assert not [name for name in names if name.endswith((".jpeg", ".jpg", ".png", ".gif"))]
    assert "thumbnail" not in package_rels
    for element in ("<w:tbl>", "<w:drawing", "<w:pict", "<w:txbxContent", "<w:vanish"):
        assert element not in body


def test_docx_starts_with_name_then_contact_line(example: RenderInput, example_docx: bytes) -> None:
    paragraphs = docx.Document(io.BytesIO(example_docx)).paragraphs
    assert paragraphs[0].text == example.basics.name
    opening = docx_text(example_docx)[:300]
    assert example.basics.email in opening


def test_docx_uses_named_styles(example: RenderInput, example_docx: bytes) -> None:
    paragraphs = docx.Document(io.BytesIO(example_docx)).paragraphs
    headings = [p.text for p in paragraphs if p.style is not None and p.style.name == "Heading 1"]
    assert headings == [
        "SUMMARY",
        "EXPERIENCE",
        "SKILLS",
        "EDUCATION",
        "PROJECTS",
        "CERTIFICATIONS & INTERESTS",
    ]
    bullets = [p.text for p in paragraphs if p.style is not None and p.style.name == "List Bullet"]
    expected = [b for role in example.roles for b in role.bullets]
    expected += [b for project in example.projects for b in project.bullets]
    assert bullets == expected


# --- both -------------------------------------------------------------------------------------


def test_pdf_and_docx_carry_the_same_text(example_pdf: bytes, example_docx: bytes) -> None:
    assert squash(pdf_text(example_pdf)) == squash(docx_text(example_docx))


def test_optional_sections_are_left_out(minimal: RenderInput) -> None:
    pdf, word = pdf_text(render_pdf(minimal)), docx_text(render_docx(minimal))
    assert squash(pdf) == squash(word)
    for heading in ("PROJECTS", "CERTIFICATIONS", "EDUCATION", "INTERESTS"):
        assert heading not in pdf
        assert heading not in word
    assert "None" not in word
    assert "none" not in pdf


def test_every_string_in_the_render_input_is_printed(
    example: RenderInput, example_pdf: bytes, example_docx: bytes
) -> None:
    printed_pdf, printed_docx = squash(pdf_text(example_pdf)), squash(docx_text(example_docx))

    def strings(node: object) -> list[str]:
        if isinstance(node, str):
            return [node]
        if isinstance(node, dict):
            # Link labels are not printed; the URL is.
            return [s for key, value in node.items() if key != "label" for s in strings(value)]
        if isinstance(node, list):
            return [s for value in node for s in strings(value)]
        return []

    for value in strings(example.model_dump(mode="json")):
        assert squash(value) in printed_pdf
        assert squash(value) in printed_docx


def test_render_cli_writes_both_files(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from shortlist.cli import main

    code = main(
        [
            "render",
            str(REPO_ROOT / "templates" / "resume_selection.example.json"),
            "--fact-sheet",
            str(REPO_ROOT / "data" / "fact_sheet.example.yaml"),
            "--out",
            str(tmp_path),
        ]
    )
    assert code == 0
    assert (tmp_path / "resume.pdf").read_bytes().startswith(b"%PDF-")
    assert zipfile.is_zipfile(tmp_path / "resume.docx")
    assert "Jordan" not in capsys.readouterr().out


def test_render_cli_refuses_a_selection_that_fails_checks(tmp_path: Path) -> None:
    from shortlist.cli import main

    selection = json.loads(
        (REPO_ROOT / "templates" / "resume_selection.example.json").read_text(encoding="utf-8")
    )
    selection["fact_sheet_version"] = "not-the-version"
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(selection), encoding="utf-8")

    out = tmp_path / "out"
    code = main(
        [
            "render",
            str(bad),
            "--fact-sheet",
            str(REPO_ROOT / "data" / "fact_sheet.example.yaml"),
            "--out",
            str(out),
        ]
    )
    assert code == 1
    assert not out.exists()


def render_example(out: Path, *extra: str) -> int:
    from shortlist.cli import main

    return main(
        [
            "render",
            str(REPO_ROOT / "templates" / "resume_selection.example.json"),
            "--fact-sheet",
            str(REPO_ROOT / "data" / "fact_sheet.example.yaml"),
            "--out",
            str(out),
            *extra,
        ]
    )


def test_render_cli_reports_all_twelve_checks_except_the_two_on_stored_input(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert render_example(tmp_path) == 0

    out = capsys.readouterr().out
    for check in (1, 3, 4, 5, 7, 8, 9, 10, 11, 12):
        assert f"ok    check {check}:" in out
    assert RenderInput.model_validate_json((tmp_path / "resume.json").read_text(encoding="utf-8"))


def test_render_cli_fails_but_still_writes_files_when_a_file_check_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert render_example(tmp_path, "--max-pages", "0") == 1

    captured = capsys.readouterr()
    assert "FAIL  check 8:" in captured.out
    assert "do not send" in captured.err
    assert (tmp_path / "resume.pdf").exists()


def test_render_cli_compares_with_approved_resumes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert render_example(tmp_path / "first") == 0
    approved = json.loads((tmp_path / "first" / "resume.json").read_text(encoding="utf-8"))
    approved["roles"][0]["positions"][1]["title"] = "Associate Solutions Engineer"
    earlier = tmp_path / "earlier.json"
    earlier.write_text(json.dumps(approved), encoding="utf-8")
    capsys.readouterr()

    assert render_example(tmp_path / "second", "--approved", str(earlier)) == 1
    assert "FAIL  check 7:" in capsys.readouterr().out
