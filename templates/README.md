# Templates

| File | What it is |
|---|---|
| `resume.typ` | The PDF template (Typst). Single column, real headings, contact details in the body. **Not yet compiled.** |
| `resume_selection.example.json` | What the model outputs for one posting: fact IDs, order, optional rephrases, skills. Validates against `schemas/resume_selection.schema.json` |
| `resume.example.json` | The resolved render input: the selection merged with identity facts copied from `data/fact_sheet.example.yaml` by code. Both the PDF and DOCX renderers read this shape |

The pipeline is: fact sheet + posting → **selection** (model) → validators → **render input** (code) → DOCX and PDF.

The DOCX is not a template file. It is built in code with python-docx from named styles so the output is deterministic; see `services/rendering/`.

Layout rules and their sources: [`docs/resume-format.md`](../docs/resume-format.md).
