# Resume format

The rules the renderer follows, and the evidence for each. Full notes with URLs: `research_notes/Unverified items check/resume_tailoring.md`.

## Is there a template with a very high response rate?

No credible evidence says so. Claims that a particular template gets more interviews come from template sellers and career blogs and cite no data that can be traced. What the evidence does support is narrower and more useful:

1. **Layout decides whether a parser reads the resume correctly.** That is documented by the ATS vendors themselves.
2. **Content decides whether a recruiter shortlists it.** Recruiters search resume text with literal keywords, and automatic rejection in Greenhouse and Ashby is driven by answers to application questions, not by a resume keyword score.

So this project uses one plain, parser-safe layout and puts its effort into content: selecting the right facts for each posting and using the posting's own terms for skills the owner really has.

## Layout rules

| Rule | Why |
|---|---|
| Single column | Greenhouse lists columns and tables as causes of failed parses; Textkernel rates columns "Fatal" |
| No tables, text boxes, images, icons or photos | Same sources |
| Name and contact details in the body at the very top, never in a header or footer | Greenhouse and Textkernel both flag contact details in headers, footers or text boxes |
| Standard section headings: Summary, Experience, Skills, Education, Projects, and a closing section named for what it holds, at most "Certifications, Leadership & Interests" | Parsers segment on headings; Greenhouse flags resumes with no clear sections |
| One employer per block: employer and location on the first line, then one line per title held there with its own dates; date ranges never split across lines | Workday says parsing varies with format and word order. Several titles at one employer share a bullet list, the usual way to show promotions (D26) |
| In the PDF, a hyphenated word is never broken across lines | A parser that rejoins lines reads "labor-" + "management" as "labormanagement". Fixed by `tests/test_rendering.py` |
| Titles written out in full | Recruiter keyword search is literal |
| Real text, embedded standard font, ligatures off, no icon fonts | A text-based PDF is safe in practice; the failures are ligatures and fonts that do not map to text |
| Under 2.5 MB, at most 1 page | Greenhouse's parse limit; the owner's page limit. One page is the convention for a candidate with under about 8 to 10 years of experience |
| No hidden text, no keyword lists in metadata | Detected and penalised: Greenhouse reports white text in about 1% of resumes, and a 2026 study built detectors for hidden injections |

## PDF or DOCX

Both are generated from the same content.

| ATS | Default | Reason |
|---|---|---|
| Greenhouse, Lever, Ashby | PDF | Both formats are accepted with no stated preference; PDF preserves appearance |
| Workday, iCIMS, unknown | DOCX | These autofill form fields from the parse; Textkernel (a widely embedded parser) advises against PDF |

The card shows the recommendation; the owner chooses.

## Section order

1. Name and contact line (email, phone, city, LinkedIn, GitHub or portfolio)
2. Summary: 2–3 sentences, each citing fact IDs
3. Experience: reverse chronological; 3–6 bullets for recent roles, fewer for older ones
4. Skills: grouped, drawn only from the fact sheet. One line per category. Within a category, two or more chosen skills that share a `group` on the fact sheet print as one item, for example "AWS (Lambda, S3)"; a group with one chosen skill prints the skill's plain name
5. Education
6. Projects (if any): the name, its link when the project is published, then one or more bullets saying what it does. No dates and no link for an unpublished project (owner, 2026-12-09)
7. Certifications, Leadership & Interests, one section with a labelled line for each (owner, 2026-12-09). The heading names only the parts present, and a section holding one part takes that name with no label. Certifications are copied from the fact sheet. Leadership: offices held outside paid work, such as a club or a volunteer group, declared under `leadership` on the fact sheet, chosen by ID (at most four) and copied by code. Interests: one line of hobbies, copied from the fact sheet. The owner asked for it on 2026-12-09 to show some personality. The model may choose which interests to list (at most eight) and in what order, never their wording; an interest marked `must_include` always prints last

## Bullet style

Action, what was done, result with a number where one exists. The model may reword for the posting's vocabulary but must keep every number exactly and may not add a technology that the fact does not list.

## Template files

- Layout: `src/shortlist/rendering/layout.py` turns the render input into an ordered list of blocks. Both renderers walk that list, so the two files always carry the same text in the same order.
- PDF: [`templates/resume.typ`](../templates/resume.typ), compiled by `src/shortlist/rendering/pdf.py`. It decides only how each kind of block looks.
- DOCX: built by `src/shortlist/rendering/word.py` with python-docx from named styles.
- Example render input: [`templates/resume.example.json`](../templates/resume.example.json).
