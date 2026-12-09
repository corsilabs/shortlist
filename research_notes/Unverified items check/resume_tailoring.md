# Tailored, ATS-parseable resumes for the job-application agent

Research date: 2026-12-09. Scope: file format, content and keywords, rendering on AWS Lambda, grounded tailoring, and pre-approval validation.

Labels used below:
- **[Vendor doc]** is an ATS's or parser vendor's own help or developer documentation.
- **[Vendor claim]** is vendor marketing, a vendor survey, or a press release.
- **[Research]** is a peer-reviewed paper, an arXiv preprint, or an academic report.
- **[Secondary]** is press coverage or a third-party blog.
- **[Tested]** means I ran it locally today.
- **[Judgement]** is my own inference.

---

## Summary of findings

1. **PDF and DOCX are both accepted by Greenhouse and Lever.** Neither vendor's docs say one format parses better.
   - Greenhouse lists .doc, .docx, .pdf, .rtf and .txt. [Vendor doc] https://support.greenhouse.io/hc/en-us/articles/360052218132-Supported-file-types-for-resumes-and-cover-letters
   - Lever lists Word, PDF, RTF, WordPerfect, HTML and ODF, with a 10 MB limit. [Vendor doc, read from a search snippet because the page would not render] https://help.lever.co/hc/en-us/articles/20087345054749
   - Ashby's and Workday's public docs do not list resume file types for parsing. Ashby added .txt and .md upload fields. https://www.ashbyhq.com/product-updates/txt-md-application-file-field
2. **Greenhouse names the layout features that cause failed or partial parses.** [Vendor doc] https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse
   - Graphics, photos and word art.
   - Tables, headers and footers.
   - Name and contact details placed in a header, footer or text box.
   - Columned layouts.
   - Missing clear sections.
   - Files over 2.5 MB.
   - Image-only resumes.
3. **Workday says parse results "can vary based on resume format and order of words".** It recommends resumes without images or image-based styles. Workday parsing does not fill the Languages or Skills fields. [Vendor doc] https://doc.workday.com/admin-guide/en-us/human-capital-management/recruiting/candidates/set-up-prospects-and-candidates/hdc1552497830785.html
4. **Textkernel (which now includes Sovren) is the only vendor that warns against PDF.** [Vendor doc] https://developer.textkernel.com/tx-platform/v10/resume-parser/overview/getting-started/
   - Its docs say: "If you want to minimize conversion problems, don't use PDF documents." Most failures it sees come from corrupt PDFs.
   - It adds that "the vast majority of problems in parsing are not from processing the plain text, but from conversion to plain text."
   - Its Resume Quality output marks PDF input as a "Major Issue" (code 300). It treats columnar data as a "Fatal" problem (433: "a HUGE MISTAKE … rather than in a simple top-to-bottom, all-across-the-page format"). It flags contact details anywhere but the top (311) and date ranges split over several lines (418). [Vendor doc] https://developer.textkernel.com/tx-platform/v10/resume-parser/overview/parser-output
   - Textkernel estimates that at least 15% of CVs use columns. It says it has improved column handling with a machine-learning model: well-rendered CVs rose from 62% to 90% in its own review. [Vendor claim] https://textkernel.com/learn-support/blog/improving-extraction-from-column-resumes
5. **The "ATS keyword score auto-rejects you" claim is mostly false for these ATSs.** Ranking and scoring tools do exist.
   - Greenhouse and Ashby auto-reject only on answers to application questions (knockout questions), not on resume keywords. [Vendor doc] https://support.greenhouse.io/hc/en-us/articles/203105595-Application-Rules-Overview and https://docs.ashbyhq.com/auto-reject-applications
   - Ashby's AI-Assisted Application Review marks each recruiter-defined criterion as met, not met or undecided, and adds a "criteria met %" column. The docs describe it as a review aid and do not mention auto-rejection. [Vendor doc] https://docs.ashbyhq.com/ai-assisted-application-review
   - Workday HiredScore grades applicants A to D on how well the resume matches the posting's required and preferred qualifications. The grade docs do not mention auto-rejection. [Vendor doc] https://doc.workday.com/hiredscore/en-us/workday-hiredscore/recruiter-productivity-/reference--candidate-grades.html
   - Recruiters search and filter. Lever has a keyword and Boolean search with a "Resume" filter that matches literal words in the resume, plus filters on parsed company, title and dates. [Vendor doc] https://help.lever.co/hc/en-us/articles/20087317030685 and https://help.lever.co/hc/en-us/articles/20087212721309
   - Greenhouse supports Boolean candidate search. [Vendor doc] https://support.greenhouse.io/hc/en-us/articles/202360199-Search-candidates-using-Boolean-queries
   - The "75% of resumes are rejected by the ATS" figure has no traceable source. [Secondary] https://enhancv.com/blog/does-ats-reject-resumes/
   - Credible research does show that rigid hiring filters exclude qualified people. The HBS/Accenture "Hidden Workers" study found that 88% of employers agree qualified high-skill candidates are screened out for not matching the exact criteria. That concerns filters such as degree requirements and employment gaps, not keyword density. [Research] https://nahr.shrm.org/sites/default/files/hiddenworkers09032021.pdf (copy of the report; summary: https://news.harvard.edu/gazette/story/2021/09/new-study-says-hidden-workers-are-being-excluded/)
6. **Hidden text and keyword stuffing are detected, and recruiters punish them.**
   - A 2026 study of about 196,700 real resumes found that about 1% contained hidden prompt injections, and over 90% of those were hidden keywords. The authors deployed rule-based checks (tiny font, background-coloured text) and a check that compares the rendered page with the extracted text in hireEZ production. [Research] https://arxiv.org/abs/2605.28999
   - Greenhouse found white-text messages in about 1% of the resumes it processed, and a recruiter is quoted saying such candidates are "almost always eliminated". [Secondary] https://builtin.com/articles/hidden-ai-prompts-in-resume
   - In Greenhouse's 2026 employer survey (n=1,347), 28% of employers said they had seen hidden text and 49% had seen candidates claim skills they lack. [Vendor claim] https://www.greenhouse.com/newsroom/nine-in-ten-employers-believe-theyve-turned-away-real-candidates-as-ai-floods-job-applications
7. **Grounded tailoring has some published evidence, though thin.** A 2026 preprint tested a layered design on synthetic resumes. The layers are temporal checks, deterministic contamination detection, structural invariants, prompt grounding and an evaluator agent. Detected hallucinations fell from 2.48–5.36 to 0.04–0.24 per resume. Prompt grounding alone was not enough at higher temperatures or with weaker models. [Research, n=25 synthetic resumes] https://arxiv.org/abs/2607.01457
   - ResumeFlow (2024) proposed "content preservation" and hallucination metrics for LLM resume tailoring. [Research] https://arxiv.org/abs/2402.06221
8. **Open-source prior art.**
   - Resume Matcher (about 29.6k stars) bans new skills, employers and metrics through the prompt only. Its ATS score is plain code. It renders PDF with headless Chromium. https://github.com/srbhr/resume-matcher
   - RenderCV turns YAML into PDF through Typst, with JSON Schema validation. It started on LaTeX and moved to Typst. https://github.com/rendercv/rendercv and https://pypi.org/project/rendercv/
   - JSON Resume is a de-facto schema, but its highlights have no IDs. https://jsonresume.org/schema
9. **Rendering recommendation (details in section 3): avoid LibreOffice, Chromium and LaTeX.** Generate both files from the same tailored JSON in one zip-deployed Python Lambda:
   - DOCX with python-docx, with the zip timestamps normalized.
   - PDF with the Typst Python binding, with a fixed creation timestamp.
   - Typst's wheel is about 34 MB (v0.15.2, 2026-11-05). https://pypi.org/project/typst/
   - Typst PDFs are tagged by default since 0.14, and PDF/UA-1 is opt-in. https://typst.app/docs/changelog/0.14.0/
   - Typst takes `--creation-timestamp` or `SOURCE_DATE_EPOCH` for reproducible output. https://man.archlinux.org/man/extra/typst/typst-compile.1.en
   - python-docx output is not byte-deterministic out of the box. Rewriting the zip with fixed entry timestamps makes it byte-identical. [Tested]

---

## 1. File format

### What the ATS docs say

| ATS | Accepted resume types (official) | Parsing guidance (official) | Notes |
|---|---|---|---|
| Greenhouse | .doc .docx .pdf .rtf .txt; uploads up to 100 MB ([link](https://support.greenhouse.io/hc/en-us/articles/360052218132-Supported-file-types-for-resumes-and-cover-letters)) | Cannot parse files over **2.5 MB**. Lists the layout failures above. Asks for company names with "Inc./LLC/Ltd" and job titles written out in full ([link](https://support.greenhouse.io/hc/en-us/articles/200989175-Unsuccessful-resume-parse)) | No PDF-vs-DOCX preference. Failed parses also come from "characters that aren't recognized" ([link](https://support.greenhouse.io/hc/en-us/articles/200721684-Why-didn-t-the-candidate-s-resume-import-correctly)) |
| Lever | Word, PDF, RTF, WordPerfect, HTML, ODF; 10 MB ([link](https://help.lever.co/hc/en-us/articles/20087345054749), from a search snippet because the page would not render) | Convert scanned documents first | Search filters use parsed company, title and dates ([link](https://help.lever.co/hc/en-us/articles/20087212721309)) |
| Ashby | Not documented for resumes. Upload fields now accept .txt and .md ([link](https://www.ashbyhq.com/product-updates/txt-md-application-file-field)) | None found | The AI review reads the resume, or the profile if there is no resume ([link](https://docs.ashbyhq.com/ai-assisted-application-review)) |
| Workday | Not documented in public docs. Each employer sets its own types and size limit [Secondary] | Results "can vary based on resume format and order of words"; avoid images. Skills and Languages are **not** auto-filled ([link](https://doc.workday.com/admin-guide/en-us/human-capital-management/recruiting/candidates/set-up-prospects-and-candidates/hdc1552497830785.html)) | HiredScore needs a resume to grade the applicant |
| iCIMS, SmartRecruiters | No official parsing docs found. Third-party guides say PDF, DOCX and TXT [Secondary, unverified] | — | — |

### Parser vendors
- **Textkernel / Sovren** [Vendor doc]
  - Says to avoid PDF to minimize conversion problems. The problem is mostly corrupt or badly made PDFs.
  - Says that once text extraction fails, nothing downstream can recover it.
  - Uses OCR for image documents (about 5% of inputs), limited to 10 pages and 120 s.
  - Its quality codes rank columns, split dates and contact details outside the top of the page as Major or Fatal.
  - https://developer.textkernel.com/tx-platform/v10/resume-parser/overview/getting-started/ and https://developer.textkernel.com/tx-platform/v10/resume-parser/overview/parser-output
- **Sovren's old tips memo** said many of its own "don'ts" (headers, footers and so on) were not a problem for Sovren itself, but advised caution because other parsers exist. [Secondary copy, provenance unverified] https://www.scribd.com/document/634196842/TipsForElectronicResumes-pdf
- **Affinda** says it handles two-column CVs, scans and photos. It accepts PDF, DOC(X), RTF, TXT, HTML, images and ODT, up to 20 pages by default. It publishes no layout accuracy figures. [Vendor claim] https://docs.affinda.com/page/resume-parser-product-guide
- **RChilli** has a "Resume Quality" output similar to Textkernel's. https://docs.rchilli.com/kc/c_Rchilli_resume_parser_resume_quality

### Are text-based PDFs safe?
Yes, with conditions [Judgement, based on the docs above]:
- Every ATS checked accepts PDF.
- The documented failures involve image-only, corrupt or visually complex PDFs: columns, graphics, text boxes, contact details in headers or footers, and unrecognized characters.
- A single-column PDF generated by software, with embedded fonts and correct Unicode mappings, is low risk.
- Textkernel-family parsers are the one documented case where DOCX is the safer input.

PDF risks to guard against:
- Ligature glyphs ("fi", "fl") that extract incorrectly.
- Fonts without ToUnicode maps, which produce `(cid:NN)` or U+FFFD in the extracted text.
- Icon fonts used for the phone and email symbols.
- Reading order broken by absolutely positioned text.

All of these can be caught with a text-extraction round-trip check (section 5).

### Layout features that break parsing
Each feature below is followed by the sources that name it:
- **Multiple columns:** Greenhouse; Textkernel code 433 (Fatal); Textkernel's column blog.
- **Tables:** Greenhouse.
- **Text boxes:** Greenhouse, when they hold the contact details.
- **Headers and footers:** Greenhouse. The risk is specific to each parser.
- **Graphics, photos, icons and word art:** Greenhouse and Workday.
- **Image-only or scanned files:** Greenhouse and Lever; Textkernel needs OCR for these.
- **Date ranges split vertically across lines:** Textkernel 418.
- **Contact details anywhere but the top:** Textkernel 311.
- **Missing or non-standard section headers:** Greenhouse; Textkernel 325.
- **Files over 2.5 MB:** Greenhouse.

**Recommended format [Judgement]:**
- Generate both files with the same content.
- Default to **DOCX** where the form uses heavy autofill (Workday, iCIMS-style forms) or the parser is unknown, because Textkernel flags PDF as a "Major Issue".
- Either file is fine for Greenhouse, Lever and Ashby, where a recruiter mostly reads the file. Greenhouse also converts uploads to a PDF preview.
- Let the human reviewer pick on the tracker card. Both files must pass the same validation checks.

---

## 2. Content and keywords

### Is the "ATS keyword score" real?
- **Auto-reject exists, but it runs on form answers.**
  - Greenhouse's auto-reject is triggered "when an applicant's response to a question fulfills the rule's conditions". Only yes/no, single-select and multi-select questions can trigger it. [Vendor doc] https://support.greenhouse.io/hc/en-us/articles/203105595-Application-Rules-Overview
  - Ashby: "The Rejection Condition is based on application questions," and it runs only at submission. [Vendor doc] https://docs.ashbyhq.com/auto-reject-applications
  - **For the agent: the answers to knockout questions matter more for auto-rejection than resume keywords.** They need the same grounding and human review.
- **Scores and grades exist, and they inform rankings.**
  - Workday HiredScore grades A–D on required and preferred qualification match. [Vendor doc]
  - Ashby gives a per-criterion met / not met / undecided result and a "criteria met %" column. [Vendor doc]
  - Neither doc describes auto-rejection on the grade. These matchers judge qualifications from the resume text, not keyword density. [Judgement, based on the docs' wording]
- **Keyword search is literal.** Lever's "Resume" filter matches only when the word appears in the resume. [Vendor doc] https://help.lever.co/hc/en-us/articles/20087317030685
- **Third-party "match rate" tools (Jobscan, Resume Matcher's score) imitate an ATS. They are not ATS features.**
  - Jobscan's own survey of 384 recruiters says 76.4% filter on skills first and 55.3% on job title. [Vendor claim, methodology not public] https://www.jobscan.co/blog/fortune-500-use-applicant-tracking-systems/
  - Enhancv's survey of 25 recruiters says ATSs rarely auto-reject. [Vendor claim, small sample] https://enhancv.com/blog/does-ats-reject-resumes/

### What this means for tailoring
1. **Use the posting's exact terms for skills the candidate really has.** This serves both literal Boolean search (Lever, Greenhouse) and LLM criteria matching (Ashby, HiredScore).
   - Store aliases in the fact sheet, for example `Kubernetes` with alias `K8s`, or `AWS Lambda`. The tailor may pick the alias the posting uses.
   - Spell out acronyms once: "Infrastructure as Code (IaC)".
2. **Job titles are filter fields** (Lever's parsed title filter; Jobscan's 55% figure).
   - Use the real title, written out in full as Greenhouse asks.
   - An optional headline line can state the target role, for example "Forward Deployed Engineer". It must be backed by facts and is never a change to a past title.
3. **Order matters more than volume** [Judgement]. Put the bullets most relevant to the posting first within each role, and the most relevant skills first. Drop irrelevant bullets rather than add filler.
4. **Do not stuff keywords.** Show each skill in context in a bullet, not as a long list. There is no evidence that repeating a term helps. Recruiters read the result, and the Grounded Optimization paper counts cross-domain "terminology contamination" as a form of hallucination.
5. **Report gaps, never fill them.** If a required skill from the posting is not in the fact sheet, show it to the human as a gap on the tracker card. This connects to the existing "Missing experience" deny reason.

### Hidden-text and stuffing detection
- **Research:** a production detector at hireEZ checks for tiny fonts, background-matching colours and low-visibility text, then classifies flagged text with an LLM. A vision-language model also compares the rendered page with the extracted text. About 1% of 196.7k resumes contained injections. https://arxiv.org/abs/2605.28999
- **Greenhouse:** about 1% of resumes contained white text, and recruiters see the text after parsing because parsing strips formatting. [Secondary] https://builtin.com/articles/hidden-ai-prompts-in-resume
- **ManpowerGroup** reportedly sees it in about 10% of resumes. [Secondary] Same source as above.
- **Textkernel** documents no hidden-text detection (none appears in the parser-output docs).
- **For the agent:** the validator must prove our own output has **no** hidden or low-visibility text and no stuffed PDF or DOCX metadata (section 5).

---

## 3. Rendering pipeline on AWS Lambda

Lambda limits: a zip package can be 250 MB unzipped, and a container image up to 10 GB. https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html

| Option | DOCX? | PDF fidelity | Package and cold start | Deterministic bytes | Reviewer diff |
|---|---|---|---|---|---|
| **docxtpl / python-docx → LibreOffice headless → PDF** | Native (python-docx 1.2.0 wheel is 0.25 MB; docxtpl 0.20.2) | Good. LibreOffice reflows Word layout and substitutes fonts unless you bundle them [Judgement] | The old Brotli layer was 85–95 MB and took about 1–2 s to unpack on cold start; that layer is now **deprecated** ([link](https://github.com/shelfio/libreoffice-lambda-layer)). The current route is a container image (shelfio base, LibreOffice 25.2), reported at about 877 MB for an older version ([link](https://github.com/shelfio/libreoffice-lambda-base-image)). Slow first cold start after each deploy ([link](https://builder.aws.com/content/3GXwr9Ud9Hdcf1UXAWoM0mWLmNv/everything-that-broke-when-i-put-chromium-and-libre-office-inside-one-lambda-function)) | DOCX: yes, once the zip is normalized [Tested]. LibreOffice's PDF output embeds dates and IDs (not verified) | Diff the JSON |
| **Typst** (Python binding `typst`) | No. Pair with python-docx | High. Tagged PDF by default since 0.14; PDF/UA-1 and PDF/A are opt-in ([link](https://typst.app/docs/changelog/0.14.0/)) | 34 MB wheel, in-process, no unpack step ([link](https://pypi.org/project/typst/)) | Yes, via `--creation-timestamp` / `SOURCE_DATE_EPOCH` ([link](https://man.archlinux.org/man/extra/typst/typst-compile.1.en)). Confirm with a double-render test in CI | Diff the JSON; templates are plain text |
| **HTML → WeasyPrint** | No | Good for simple CSS | Needs native Pango and HarfBuzz → layer or container (v70.0, 2026-09-08) | Unverified. Has a `--pdf-identifier` option ([link](https://manpages.debian.org/testing/weasyprint/weasyprint.1)) | The same HTML can be shown in the tracker |
| **HTML → headless Chromium** | No | Good | @sparticuz/chromium: 67 MB Brotli → 209 MB unpacked. Cold start measured at 5.2–11.8 s billed depending on memory; ≥1,600 MB memory suggested ([link](https://www.scrapingbee.com/blog/playwright-puppeteer-aws-lambda-web-scraping/)) | Embeds a creation date (not verified) | Same as WeasyPrint |
| **LaTeX** (pdfTeX / Tectonic) | No (Pandoc could produce it) | Excellent typography. Text extraction needs care: ligatures, `\pdfgentounicode`, T1 fonts [Judgement / practitioner knowledge] | TeX Live is large; Tectonic is smaller but downloads packages at runtime unless they are cached | pdfTeX honours `SOURCE_DATE_EPOCH` for CreationDate, ModDate and ID ([link](https://lists.alioth.debian.org/pipermail/reproducible-builds/Week-of-Mon-20151130/004022.html)) | Diff the JSON |

### Recommendation
**Use one canonical tailored manifest (JSON) and two native renderers, without LibreOffice:**
1. `tailored_manifest.json` contains selected `fact_id`s, their order, any approved rephrasings, and the template and version. Canonicalize it (sorted keys, UTF-8, no whitespace) and hash it with SHA-256. **The approval binds to this hash**, as the existing approval-queue design already does.
2. **DOCX** is built with python-docx from a fixed `reference.docx` that defines the styles: single column, built-in Heading and List Bullet styles, no tables, text boxes, header/footer content or images. Then rewrite the zip with every entry dated 1980-01-01 and the original entry order. **[Tested today: two raw saves 4 s apart had different hashes because of zip entry timestamps; `word/document.xml` was identical; after normalization the files were byte-identical and python-docx could still open them.]**
3. **PDF** is built with `typst.compile(template, sys_inputs={"data": manifest_json})` [Judgement: confirm the parameter name against binding v0.15.2]. Set:
   - a fixed creation timestamp (the manifest's approval-request time, or 0);
   - `set text(ligatures: false)`;
   - a bundled open-licence font such as Source Sans or Inter, embedded;
   - PDF tags left on;
   - `document(title:, author:)` set to fixed values, with no keywords.
4. Store both files in S3 under the manifest hash, and record each file's SHA-256 next to it.
5. **Show the diff from data, not from the files.** The tracker shows:
   - bullets added or removed against the base resume;
   - reordering, shown as position changes;
   - a word-level diff of each rephrased bullet against the fact sheet's canonical text;
   - skills added or removed;
   - plus a preview of the extracted PDF text, which is what the ATS will see.

**Why:**
- It gives both formats from one source of truth.
- It fits in a small zip Lambda (about 40 MB), with no 1–12 s unpack or browser cold start.
- Its output is deterministic, so hashes are stable across re-renders.
- Typst's tagged PDF is good for text extraction.
- RenderCV, a mature YAML → Typst CV tool, made the same move from LaTeX to Typst.
- **Trade-off:** the DOCX and PDF will not look pixel-identical. That is acceptable because neither is derived from the other, and both are validated against the same expected text.

---

## 4. Tailoring method (grounded)

### Evidence
- **Grounded Optimization (arXiv 2607.01457, July 2026)** [Research]
  - Hallucination types it names: anachronistic technologies, cross-domain terminology contamination, structural changes and fabricated content.
  - Layers: temporal validation, deterministic contamination detection, structural invariant enforcement, prompt-level grounding and an evaluator agent.
  - Detected hallucinations fell from 2.48–5.36 to 0.04–0.24 per resume. Prompt grounding alone reached zero only at low temperature with a strong model.
  - Limits: 25 synthetic resumes and the authors' own detectors.
  - **Lesson: deterministic checks are needed; a careful prompt is not enough.** https://arxiv.org/abs/2607.01457
- **ResumeFlow (arXiv 2402.06221, 2024)** [Research]: a GPT-4/Gemini pipeline with "job alignment" and "content preservation" metrics. It explicitly warns about hallucination and suggests RAG or knowledge-graph grounding. https://arxiv.org/abs/2402.06221
- **Employer side:** 49% of employers have seen candidates claim skills they lack. [Vendor claim, Greenhouse 2026] Fabricated skills are a known red flag, not a harmless optimization.

### Open-source projects and their design choices
| Project | Design | Lesson for this agent |
|---|---|---|
| Resume Matcher (github.com/srbhr/resume-matcher, Apache-2.0, about 29.6k stars) | Master resume → tailored resume. Prompts forbid adding skills, tools, employers or metrics. A deterministic "ATS score" (keywords 40%, skills 20%, title 15%, sections 15%, date consistency 10%). "ATS Check" renders the PDF and shows the extracted text. PDF only, through Playwright Chromium | The text-extraction preview is a good pattern. A prompt-only ban is weak. |
| RenderCV (github.com/rendercv/rendercv, MIT, about 18k stars, v2.8 2026-03-21) | YAML source with JSON Schema validation and strict error reports → Typst → PDF. Moved from LaTeX to Typst | Use schema validation and template rendering. Data is separate from layout. |
| JSON Resume (jsonresume.org/schema, v1.11.0) | Standard sections; `work[].highlights` are plain strings with **no IDs** | Extend it with `id` on each highlight, or use your own schema. |
| cvloom, sira, weave-cv, mkcv (PyPI / GitHub) | YAML master files, "declarative and diffable" tailoring profiles, "don't invent skills" claims, bounded retries, RenderCV-compatible output | These are README claims only, not verified. They show the same pattern. |
| AIHawk (feder-cr/Jobs_Applier_AI_Agent) | YAML profile with LLM-generated applications and auto-apply | Opposite philosophy (auto-submit). No grounding checks found. |

### Recommended design
- **Fact sheet**, version-controlled and human-maintained:
  - `roles[]` with `role_id`, an exact `employer`, `title`, `location`, `start` and `end` (YYYY-MM), and `bullets[]` of `{fact_id, text, metrics[], skills[], tags[], evidence_note}`.
  - `skills[]` with `{skill_id, canonical, aliases[], first_used (YYYY), last_used}`.
  - `education[]`, `certs[]` and `contact{}`.
- **The LLM's job is narrow.** It outputs JSON only, as structured output or Bedrock tool-use:
  - the `fact_id`s to include, in order;
  - optional `rephrase` text for each `fact_id`;
  - the skill IDs to list;
  - an optional summary built only from `fact_id`s;
  - optionally, an alias choice for each skill.
  - **The LLM never outputs employers, titles, dates, contact details or education.** The renderer copies those from the fact sheet using `role_id`.
- **Allowed rephrasing:** reorder clauses, swap in an alias from the fact sheet, trim words, change tense. **Not allowed:** new numbers, new technologies, new scope words such as "led", "architected" or "owned" that the fact does not contain, or moving a bullet to another role.
- **Regenerate when denied.** This fits the existing "regenerate once using the deny reason" rule: the reason is passed as an instruction, and the validator runs again.

### Risks to design against
1. **Invented skills**, including plausible neighbours of real ones: "Terraform" because the candidate used CloudFormation, or "Kafka" because they used Kinesis.
2. **Anachronisms**: a technology used before it existed or before the candidate learned it. Catch this with `first_used` and the role's dates.
3. **Inflated metrics or scope**: "20%" becoming "30%", or "contributed" becoming "led".
4. **Misattribution**: a bullet from role A appearing under role B.
5. **Inconsistent titles and dates across versions.** Recruiters at the same company, or background checks, may see several versions. Avoid this by never letting the LLM generate those fields, and by checking against previously approved versions.
6. **Terminology contamination**: posting jargon for a domain the candidate never worked in.
7. **Unsupported summary claims**: the summary or headline is where invention most often slips in [Judgement]. Require `fact_id` citations for every sentence in it.

---

## 5. Validation checklist (Lambda, before the approval queue)

Hard fails block the item and trigger regeneration. Warnings appear on the card.

**Grounding (hard fail)**
1. The manifest passes JSON Schema validation. Every bullet has a `fact_id` that exists in the current fact-sheet version and sits under the same `role_id` as in the fact sheet.
2. Employer, title, location and start/end dates match the fact sheet exactly. The renderer copies them from the fact sheet, and the check confirms the rendered text. Dates use one format, and multi-line date ranges are not allowed.
3. Each rephrased bullet keeps the fact's numbers exactly: every number, %, $ and multiplier is equal.
4. Each rephrased bullet names no technology or skill outside that fact's `skills[]` and their aliases.
5. Optional: an LLM-judge check that the rephrased bullet is entailed by the fact, with the result logged.
6. The skills section lists only fact-sheet skills, by canonical name or a declared alias. No skill is listed whose `first_used` falls after the end of the roles that cite it.
7. Every summary or headline sentence cites `fact_id`s and passes checks 3 and 4.
8. Education and certifications match the fact sheet exactly.
9. Contact details (name, email, phone, LinkedIn or portfolio URLs) match the profile exactly and appear in the body at the top, not in a header, footer or text box.
10. Cross-version check: titles and dates match every previously approved version for any employer.

**Parseability (hard fail)**
11. The PDF has at most N pages (default 2), counted with pypdf. The DOCX is held to the same content and line budget.
12. **Text-extractable:** text extracted from the PDF (pdfminer.six or pypdf) and the DOCX (python-docx) matches the expected plain text from the manifest, with normalized similarity of at least 0.98.
    - There is no U+FFFD, no `(cid:`, and no ligature code points.
    - Sections appear in the expected order.
    - The name and email appear in the first about 300 characters.
13. Layout lint:
    - DOCX: no `w:tbl`, `w:txbxContent`, drawings or images; empty header and footer parts; a single `w:cols`; only allowed styles.
    - PDF: no images, all fonts embedded, tagged, one text column (check x-positions of text blocks).
14. Section headings come from an allow-list (Summary, Experience, Education, Skills, Projects, Certifications).
15. Each file is under 2.5 MB (Greenhouse's parse limit). The filename is `First-Last-Resume.{pdf,docx}`.

**Integrity (hard fail)**
16. No hidden or low-visibility text:
    - every text span has dark colour on a white page and a font size of at least 9 pt;
    - no text lies outside the page box;
    - no zero-width characters;
    - PDF and DOCX metadata (title, subject, keywords, description) hold fixed values with no keyword lists.
17. Deterministic: rendering the manifest a second time gives the same SHA-256 for both files. Record the manifest hash and both file hashes for approval binding.

**Information for the reviewer (warnings, not gates)**
18. Keyword report against the posting, in three groups:
    - posting terms present;
    - posting terms the candidate has but the draft omits (suggest them);
    - posting terms the candidate lacks (show as gaps, **never** add).
19. Diff against the base resume: bullets added, removed, reordered and rephrased (word-level), skills added and removed. Attach the extracted-text preview.
20. Flag any summary or headline phrase without a citation, any role more than N years old that was dropped, and any employment gap the selection creates.

---

## Open questions and what I could not verify
- I found no official Ashby, Workday, iCIMS or SmartRecruiters page listing the file types their resume parsers accept.
- Which parser each ATS uses (in-house or Textkernel, Affinda, etc.) is not publicly documented. Do not assume Textkernel's PDF advice applies to Greenhouse, Lever or Ashby.
- Not verified: byte-level determinism of Typst 0.15 PDF output across runs and platforms, and the exact Python `sys_inputs` API. Both need a CI double-render test.
- Not verified: WeasyPrint and Chromium PDF determinism, and LibreOffice's current container image size and cold start. Measure these if one of those options is reconsidered.
- The figure of 1% hidden text at Greenhouse comes from secondary press coverage (NYT via Built In), not from Greenhouse documentation.
