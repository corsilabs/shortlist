# Shortlist: a job application agent

[![CI](https://github.com/corsilabs/shortlist/actions/workflows/ci.yml/badge.svg)](https://github.com/corsilabs/shortlist/actions/workflows/ci.yml)

An AWS-native system that finds job postings, tailors a resume and cover letter to each one the owner picks, puts every draft in front of a person for approval, and tracks each application through to interviews. The person submits every application by hand.

It is also a portfolio project for a forward deployed engineer (FDE) role: the design favours the patterns an FDE would be asked to defend (deterministic orchestration around agentic steps, human approval, grounding enforced by code, evals that gate deploys).

**Status (2026-12-14):** design complete at v3. M1 in progress: the fact sheet loader, the selection resolver, all 13 hard checks, byte-stable DOCX and PDF rendering, the diff and keyword report, and the tailoring step (a model drafts the selection; one automatic repair) are built and tested. The tailoring step runs against the live API. CI runs on every pull request. Shortlist has its own AWS account, and GitHub Actions deploys to it through OIDC after the owner approves; from M2 everything is built on its deployed AWS path (D31). M2 has started: the Greenhouse, Lever and Ashby poller logic is built and tested, and so are the prompt-injection screen and the fit scorer (D35), which wait for the Guardrail to be deployed.

## What it does

1. **Finds jobs.** Polls company job boards on Greenhouse, Lever and Ashby directly. A Google Jobs search API is used only to discover new company boards.
2. **Scores fit.** A small model extracts requirements and scores each posting against the owner's profile.
3. **Lets the owner pick.** Qualified postings appear in a Jobs list. The owner picks the ones worth a resume and passes on the rest with a reason.
4. **Tailors.** For each picked posting, a drafting agent selects, orders and lightly rephrases bullets from a verified fact sheet. It never writes employers, titles, dates or contact details.
5. **Validates and renders.** Code checks every draft, then renders identical content to DOCX and PDF.
6. **Waits for approval.** The tracker shows a card with a diff against the base resume. The owner approves or denies with a reason.
7. **Hands off for submission.** Approved applications appear under "Ready to submit" with the files and answers. The owner submits on the employer's site.
8. **Tracks.** Forwarded email updates each application's status and adds confirmed interviews to a Google calendar.

## What it deliberately does not do

- Submit applications. No applicant tracking system offers a candidate-side submission API, and their forms are protected against automation.
- Bypass CAPTCHAs, evade bot detection, or disguise AI-written text.
- Read the owner's mailbox. Mail arrives by a forwarding filter.
- Invent experience. Every claim traces to a fact ID.

## Repo map

| Path | Contents |
|---|---|
| [AGENTS.md](AGENTS.md) | **Start here if you are an AI agent or new contributor.** Rules, context, conventions, build order |
| [docs/architecture.md](docs/architecture.md) | The v3 architecture: lifecycle, tracker, validation, components, cost, verification status |
| [docs/decisions.md](docs/decisions.md) | Every design decision with rationale, alternatives rejected and consequences |
| [docs/services.md](docs/services.md) | Each AWS and external service: role, configuration, gotchas, cost |
| [docs/data-model.md](docs/data-model.md) | Tables, the manifest, state machine states |
| [docs/resume-format.md](docs/resume-format.md) | Resume layout rules and the evidence behind them |
| [docs/build-plan.md](docs/build-plan.md) | Milestones in build order, each with a definition of done |
| [docs/open-questions.md](docs/open-questions.md) | **What is needed from the owner**, plus unresolved technical items |
| [docs/intake/experience-intake.md](docs/intake/experience-intake.md) | The questionnaire the owner fills in to produce the fact sheet |
| [schemas/](schemas) | JSON Schemas: fact sheet, resume selection, manifest |
| [data/](data) | Example fact sheet and profile. Real ones go in `data/private/`, which is git-ignored |
| [templates/](templates) | The Typst resume template and its example input |
| [src/shortlist/](src/shortlist) | The core Python library: pure, deterministic code with no AWS dependency. Services are thin adapters over it |
| [tests/](tests) | Unit tests for the core library |
| [services/](services) | One folder per Lambda or agent (empty skeletons with a README) |
| [infra/](infra) | CDK app (skeleton) |
| [web/](web) | Tracker front end (skeleton) |
| [evals/](evals) | Eval suite (skeleton) |
| [reports/](reports), [research_notes/](research_notes) | The research the design rests on, with sources |

## First steps

1. Owner: work through [docs/open-questions.md](docs/open-questions.md), starting with the experience intake.
2. Builder: read [AGENTS.md](AGENTS.md), then build milestone M1 in [docs/build-plan.md](docs/build-plan.md). M1 runs entirely on a laptop with no AWS account.

## Development

Needs Python 3.12. Every change goes through a pull request that passes CI; see [CONTRIBUTING.md](CONTRIBUTING.md). To report a security problem, see [SECURITY.md](SECURITY.md).

```bash
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pre-commit install     # run the checks on every commit
.venv/bin/pytest --cov           # tests; fails under 90% coverage
.venv/bin/ruff check .           # lint
.venv/bin/ruff format --check .  # formatting
.venv/bin/mypy                   # strict type check
.venv/bin/shortlist check-fact-sheet data/fact_sheet.example.yaml
.venv/bin/shortlist render templates/resume_selection.example.json \
  --fact-sheet data/fact_sheet.example.yaml --out out/   # runs the checks; writes resume.docx, resume.pdf, resume.json
.venv/bin/shortlist report templates/resume_selection.example.json \
  --fact-sheet data/fact_sheet.example.yaml --out out/ \
  --base templates/resume_selection.base.example.json \
  --keywords templates/posting_keywords.example.txt     # writes report.json and report.md

# The only command that calls a paid service. Needs `ant auth login` or ANTHROPIC_API_KEY.
.venv/bin/shortlist tailor posting.txt --fact-sheet data/fact_sheet.example.yaml --out out/
```
