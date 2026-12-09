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
| Standard section headings: Summary, Experience, Skills, Education, Certifications, Projects | Parsers segment on headings; Greenhouse flags resumes with no clear sections |
| One role per block: title, employer, location, dates on predictable lines; date ranges never split across lines | Workday says parsing varies with format and word order |
| Titles written out in full | Recruiter keyword search is literal |
| Real text, embedded standard font, ligatures off, no icon fonts | A text-based PDF is safe in practice; the failures are ligatures and fonts that do not map to text |
| Under 2.5 MB, at most 2 pages | Greenhouse's parse limit; owner's page default |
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
4. Skills: grouped, drawn only from the fact sheet
5. Education
6. Certifications, Projects (if any)

## Bullet style

Action, what was done, result with a number where one exists. The model may reword for the posting's vocabulary but must keep every number exactly and may not add a technology that the fact does not list.

## Template files

- PDF: [`templates/resume.typ`](../templates/resume.typ) — written but not yet compiled; Typst was not installed where this scaffold was made.
- DOCX: built in code with python-docx from named styles (Milestone M1). It mirrors the same sections and order.
- Example render input: [`templates/resume.example.json`](../templates/resume.example.json).
