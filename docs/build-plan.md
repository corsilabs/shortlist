# Build plan

Milestones are ordered so that each one is demoable alone and the riskiest, most valuable piece comes first.

**Status, 2026-12-14.** M1 is built and runs locally, including the live tailoring call. It closes when the owner judges a resume tailored to a real posting sendable; that review is still open. M2 is in progress: the pollers, the injection screen (deployed as `shortlist-guardrail`) and the fit scorer are built and run live. Left for M2: a scoring eval set, `DataStack`, the daily schedule and SerpApi discovery (see `AGENTS.md` §7 for the order). M3 to M6 have not been started.

## M1. Local resume pipeline (no AWS)

The core of the product. Runs on a laptop.

- Load and validate `fact_sheet.yaml` against its schema.
- Given a posting (pasted text) and the fact sheet, call Claude to produce a resume selection JSON. Any Claude access works for local development; M1 calls the Claude API directly behind a `DraftingModel` interface (D29).
- Resolve the selection against the fact sheet into render input (see `templates/resume.example.json`).
- Implement the 13 hard checks, each with a failing fixture first.
- Render DOCX (python-docx, fixed zip timestamps) and PDF (Typst).
- Print a data-level diff against the base resume and the three-group keyword report.

**Done when:** two runs on the same input produce identical hashes; every hard check has a fixture that fails it; the PDF and DOCX extract to the expected text; the owner has read one tailored resume for a real posting and judged it sendable.

**Blocked on:** the owner's fact sheet (use the example until then).

## M2. Discovery and scoring

- `company_boards` and `postings` tables; pollers for Greenhouse, Lever, Ashby with ETag and politeness rules.
- SerpApi discovery behind `GoogleJobsProvider`; apply-link resolver.
- Prompt-attack screen; Haiku 5.5 requirement extraction and fit score, run per posting before any application exists (D27).

**Done when:** a seeded list of boards yields scored postings daily, a repeat poll of an unchanged board costs one 304, and a removed posting closes after two missed fetches.

**Blocked on:** nothing. The owner answered the search preferences on 2026-12-14 (`data/private/profile.yaml`, with the boards in `data/private/boards.yaml`). SerpApi needs an account and key from the owner when its step comes.

## M3. Workflow and approval

- Step Functions lifecycle with both task-token waits; manifests in S3; decisions in Aurora.
- Tailoring agent on AgentCore Runtime; grounding via Guardrails.
- Tracker API: list jobs, pick (creates the application and starts its execution), pass, add a posting by hand; list cards, decide, download files (approval and hash check), mark submitted.

**Done when:** a picked posting can be driven end to end through the API, picking the same posting twice creates one application, a double click is a no-op, an expired card cannot be approved, and a denied draft produces exactly one revision.

## M4. Tracker UI

- Amplify app with Cognito: Jobs (pick or pass), To be approved, Ready to submit, Needs you, Submitted, Interviewing, Closed.
- Review card with data diff, keyword report, extracted-text preview, keyboard shortcuts.

**Done when:** the owner can clear a queue of ten cards with the keyboard and the time per card is recorded.

## M5. Email and calendar

- Gmail filter → SES → S3 → triage Lambda; classification and matching.
- Google Internal OAuth app; AgentCore Identity; Gateway calendar tool with Cedar policy.

**Done when:** a confirmation email closes a Ready to submit card, a confirmed interview appears on the "Job search" calendar with no attendees, and a proposal email becomes a Needs you card.

**Blocked on:** the owner creating the Google Cloud project and a receiving subdomain.

## M6. Evals, observability, pipeline

- Eval suite from fixtures and real denials; a job in the GitHub Actions deploy workflow that blocks prod on failure (D32).
- Traces keyed by execution ARN; cost per application; Budgets alarm.

**Done when:** a deliberately bad prompt change is blocked by the pipeline.

## M7. Demo

- Seeded data, a scripted walkthrough, and the architecture diagram for the video.

## Later, not planned

- Chrome extension that fills forms from an approved manifest (never clicks submit).
- Gmail API in place of forwarding.
- Suggesting new boards from companies similar to approved ones.
