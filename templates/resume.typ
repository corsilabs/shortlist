// Single-column, parser-safe resume. See docs/resume-format.md for the rules it follows.
// NOT YET COMPILED: written without Typst installed. Compile and fix in milestone M1.
//
// Usage:  typst compile --input data=resume.example.json resume.typ resume.pdf
// For byte-stable output also pass a fixed creation timestamp (see `typst compile --help`).
//
// Input is the *resolved* render input (templates/resume.example.json): the resume selection
// merged with identity facts copied from the fact sheet by code.

#let data = json(sys.inputs.at("data", default: "resume.example.json"))
#let b = data.basics

#set document(
  title: b.name + " - Resume",
  author: b.name,
  date: datetime(year: 2000, month: 1, day: 1), // fixed, so output does not vary by day
)
#set page(paper: "us-letter", margin: (x: 0.75in, y: 0.7in))
// Bundle this font with the Lambda and pass --font-path. Ligatures off so text extracts cleanly.
#set text(font: "Libertinus Serif", size: 10.5pt, ligatures: false, hyphenate: false)
#set par(justify: false, leading: 0.58em)
#set list(indent: 0.9em, body-indent: 0.5em, spacing: 0.5em)

// Real headings (not styled text) so the PDF is tagged and parsers can segment sections.
#show heading.where(level: 1): it => block(below: 0.35em, text(size: 18pt, weight: "bold", it.body))
#show heading.where(level: 2): it => block(above: 1em, below: 0.5em)[
  #text(size: 11pt, weight: "bold", upper(it.body))
  #v(-0.55em)
  #line(length: 100%, stroke: 0.5pt)
]

// Name and contact details in the body, at the very top. Never in a page header or footer.
= #b.name

#if "headline" in b and b.headline != none [#text(size: 11pt, b.headline) \ ]
#{
  let parts = (b.email,)
  if "phone" in b and b.phone != none { parts.push(b.phone) }
  parts.push(b.location)
  for l in b.at("links", default: ()) { parts.push(l.url) }
  parts.join("  |  ")
}

== Summary
#data.summary.join(" ")

== Experience
#for r in data.roles [
  *#r.title* \
  #r.employer#if "location" in r and r.location != none [, #r.location] \
  #r.dates
  #for bullet in r.bullets [
    - #bullet
  ]
  #v(0.3em)
]

#if data.at("projects", default: ()).len() > 0 [
  == Projects
  #for p in data.projects [
    *#p.name*#if "dates" in p and p.dates != none [ (#p.dates)]
    #for bullet in p.bullets [
      - #bullet
    ]
  ]
]

== Skills
#for group in data.skills [
  *#group.category:* #group.items.join(", ") \
]

== Education
#for e in data.education [
  *#e.credential* \
  #e.institution#if "end" in e and e.end != none [, #e.end] \
]

#if data.at("certifications", default: ()).len() > 0 [
  == Certifications
  #for c in data.certifications [
    #c.name, #c.issuer#if "issued" in c and c.issued != none [, #c.issued] \
  ]
]
