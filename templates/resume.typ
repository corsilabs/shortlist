// Single-column, parser-safe resume. See docs/resume-format.md for the rules it follows.
//
// Compiled by src/shortlist/rendering/pdf.py, which passes the layout as JSON in
// `sys.inputs.layout`, ignores system fonts and fixes the creation timestamp.
//
// The layout is a list of blocks (src/shortlist/rendering/layout.py). This file decides only
// how each kind of block looks. Every string is inserted as text, never evaluated as markup.

#let layout = json(bytes(sys.inputs.layout))

#set document(
  title: layout.title,
  author: layout.author,
  date: datetime(year: 2000, month: 1, day: 1), // fixed, so output does not vary by day
)
#set page(paper: "us-letter", margin: (x: 0.6in, y: 0.5in))
// Libertinus Serif ships inside the Typst compiler, so no font file is needed and the same
// font is embedded on every machine. Ligatures off so text extracts cleanly.
#set text(font: "Libertinus Serif", size: 10pt, ligatures: false, hyphenate: false)
#set par(justify: false, leading: 0.52em, spacing: 0.52em)
#set list(indent: 0.9em, body-indent: 0.5em, spacing: 0.52em)
// A hyphenated word stays on one line. Broken after the hyphen, a parser that rejoins lines
// reads "labor-" + "management" as "labormanagement". The box changes no characters.
#show regex("[\p{L}\p{N}]+(-[\p{L}\p{N}]+)+"): it => box(it)

// Real headings (not styled text) so the PDF is tagged and parsers can segment sections.
#show heading.where(level: 1): it => block(below: 0.45em, text(size: 16pt, weight: "bold", it.body))
#show heading.where(level: 2): it => block(above: 0.85em, below: 0.55em)[
  #text(size: 10.5pt, weight: "bold", it.body)
  #v(-0.6em)
  #line(length: 100%, stroke: 0.5pt)
]

#for (i, b) in layout.blocks.enumerate() {
  // A list swallows the space above the block that follows it, so add it back.
  if b.kind == "entry" and i > 0 and layout.blocks.at(i - 1).kind == "bullet" {
    v(0.2em)
  }
  if b.kind == "name" {
    heading(level: 1, b.text)
  } else if b.kind == "headline" {
    par(text(size: 10.5pt, b.text))
  } else if b.kind == "contact" {
    // Each part is boxed so an address or URL is never split across lines.
    par(b.parts.map(part => box(part)).join([#h(0.5em)|#h(0.5em)]))
  } else if b.kind == "section" {
    heading(level: 2, b.text)
  } else if b.kind == "entry" {
    block(above: 0.7em, below: 0.52em, sticky: true, strong(b.text))
  } else if b.kind == "position" {
    par[#emph(b.label)#if b.text != "" [, #b.text]]
  } else if b.kind == "detail" {
    par(b.text)
  } else if b.kind == "bullet" {
    list.item(b.text)
  } else if b.kind == "labelled" {
    par[#strong(b.label + ":") #b.text]
  } else {
    panic("unknown block kind: " + b.kind)
  }
}
