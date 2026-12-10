"""The layout: the ordered blocks of text a resume prints.

Both renderers walk this one list and only decide how each kind of block
looks. What is printed, and in what order, is decided here, so the DOCX and
the PDF cannot drift apart, and ``plain_text`` is the text a parser should be
able to read back out of either file.

The order and the section headings follow ``docs/resume-format.md``.
"""

from collections.abc import Iterator, Sequence
from enum import StrEnum

from shortlist._base import FrozenModel
from shortlist.rendering.render_input import RenderInput

CONTACT_SEPARATOR = "  |  "


class Kind(StrEnum):
    NAME = "name"
    HEADLINE = "headline"
    CONTACT = "contact"  # uses ``parts``; each part stays on one line
    SECTION = "section"
    ENTRY = "entry"  # the bold first line of an employer, project or degree
    POSITION = "position"  # ``label`` is a title or degree; ``text`` is its place and dates
    DETAIL = "detail"
    BULLET = "bullet"
    LABELLED = "labelled"  # ``label: text``, for skill groups and the closing section


class Block(FrozenModel):
    kind: Kind
    text: str = ""
    label: str | None = None
    parts: tuple[str, ...] = ()

    @property
    def line(self) -> str:
        """The block as one line of plain text."""
        if self.kind is Kind.CONTACT:
            return CONTACT_SEPARATOR.join(self.parts)
        if self.kind is Kind.LABELLED:
            return f"{self.label}: {self.text}"
        if self.kind is Kind.POSITION:
            return _joined(self.label, self.text)
        return self.text


class Layout(FrozenModel):
    title: str
    author: str
    blocks: tuple[Block, ...]


def lay_out(resume: RenderInput) -> Layout:
    basics = resume.basics
    return Layout(
        title=f"{basics.name} - Resume",
        author=basics.name,
        blocks=tuple(_blocks(resume)),
    )


def plain_text(layout: Layout) -> str:
    return "\n".join(block.line for block in layout.blocks)


def _blocks(resume: RenderInput) -> Iterator[Block]:
    basics = resume.basics

    # Name and contact details open the body. Never a page header or footer.
    yield Block(kind=Kind.NAME, text=basics.name)
    if basics.headline:
        yield Block(kind=Kind.HEADLINE, text=basics.headline)
    contact = [basics.email, basics.phone, basics.location, *(link.url for link in basics.links)]
    yield Block(kind=Kind.CONTACT, parts=tuple(part for part in contact if part))

    yield _section("Summary")
    yield _detail(" ".join(resume.summary))

    yield _section("Experience")
    for role in resume.roles:
        # The employer once, then every title held there with its own dates, so a bullet
        # from an earlier title is never dated as if it were done under a later one.
        yield _entry(_joined(role.employer, role.location))
        for position in role.positions:
            yield Block(
                kind=Kind.POSITION,
                label=position.title,
                text=_joined(position.location, position.dates),
            )
        yield from _bullets(role.bullets)

    yield _section("Skills")
    for group in resume.skills:
        yield Block(kind=Kind.LABELLED, label=group.category, text=", ".join(group.items))

    if resume.education:
        yield _section("Education")
        for degree in resume.education:
            # One line per degree: on a one-page resume the space belongs to experience.
            yield Block(
                kind=Kind.POSITION,
                label=degree.credential,
                text=_joined(degree.institution, degree.end),
            )

    if resume.projects:
        yield _section("Projects")
        for project in resume.projects:
            # Name, link if it is published, then what it does. No dates (owner, 2026-12-09).
            yield _entry(_joined(project.name, project.url))
            yield from _bullets(project.bullets)

    yield from _closing_section(resume)


def _closing_section(resume: RenderInput) -> Iterator[Block]:
    """Certifications, leadership and interests share the last section, one labelled line each.

    The heading names only what is present. A section holding one of the three takes that
    name and needs no label.
    """
    certifications = [
        _joined(certification.name, certification.issuer, certification.issued)
        for certification in resume.certifications
    ]
    parts = [
        ("Certifications", "; ".join(certifications)),
        ("Leadership", "; ".join(resume.leadership)),
        ("Interests", ", ".join(resume.interests)),
    ]
    present = [(label, text) for label, text in parts if text]
    if len(present) > 1:
        names = [label for label, _ in present]
        yield _section(f"{', '.join(names[:-1])} & {names[-1]}")
        for label, text in present:
            yield Block(kind=Kind.LABELLED, label=label, text=text)
    elif present == parts[:1]:
        yield _section("Certifications")
        yield from (_detail(certification) for certification in certifications)
    elif present:
        label, text = present[0]
        yield _section(label)
        yield _detail(text)


def _section(title: str) -> Block:
    return Block(kind=Kind.SECTION, text=title.upper())


def _entry(text: str) -> Block:
    return Block(kind=Kind.ENTRY, text=text)


def _detail(text: str) -> Block:
    return Block(kind=Kind.DETAIL, text=text)


def _bullets(texts: Sequence[str]) -> Iterator[Block]:
    return (Block(kind=Kind.BULLET, text=text) for text in texts)


def _joined(*parts: str | None) -> str:
    return ", ".join(part for part in parts if part)
