# Open questions and what is needed from the owner

Section A is what the owner must supply or decide. Section B is technical uncertainty a builder should resolve. Each item says which milestone it blocks (see [build-plan.md](build-plan.md)).

## A. Needed from the owner

### A1. Experience reference sheet — blocks M1 (the core)

The system can only select from facts it has. Supply everything, not a resume-length summary: the tailoring step chooses 12–18 bullets per posting from a much larger pool.

Fill in [`intake/experience-intake.md`](intake/experience-intake.md), or hand over whatever exists and a builder will convert it:
- every past resume and your LinkedIn export
- performance reviews, promotion write-ups, brag documents
- project write-ups, case studies, talks, publications, portfolio links
- for each role: employer, exact title, location, start and end month

Target: **6–12 facts per recent role, 3–5 per older role**, each true as written, each with its numbers. The result is `data/private/fact_sheet.yaml` in the shape of `data/fact_sheet.example.yaml`.

Then **review every fact once**. After that review, the fact sheet is the definition of "true" for the validators.

### A2. Search preferences — answered 2026-12-14

**Answered.** The owner's answers are in `data/private/profile.yaml` (git-ignored). The public boards for the target companies, found by probing each hiring system, are in `data/private/boards.yaml`; they seed `company_boards` once DataStack exists. Two target companies have no Greenhouse, Ashby or Lever board and wait for Google Jobs discovery. The list below is what the answers covered.


Fill in `data/profile.example.yaml` → `search`:
- role titles and seniority
- locations, and remote / hybrid / onsite
- 5–8 Google Jobs queries
- target companies (20–50 is a good start) and excluded companies
- must-haves and deal-breakers

### A3. Attestation answers — blocks M3

`profile.yaml` → `attestations` and `compensation`: work authorization, sponsorship, relocation, start date, notice period, clearance, the exact salary-expectation answer, and whether to answer or decline demographic questions. Code prints these verbatim.

### A4. Voice samples — improves M3

Three to five passages you wrote yourself (a cover letter you liked, a long email, a post). Used to match tone and to power the "not my voice" eval.

### A5. Resume template — proposed, needs your sign-off

Proposal: the plain single-column layout in [`resume-format.md`](resume-format.md) and `templates/resume.typ`. There is no credible evidence that any particular template raises response rates; the evidence supports parser-safe layout and relevant content. Decide:
- Is one plain layout acceptable, or do you want a second, more designed PDF for roles where a person reads it first?
- Font preference (default: Libertinus Serif; any embeddable font with a licence that allows bundling works).
- Section order, and whether to include a Projects section by default.

### A6. Accounts and access — blocks M2, M3, M5

Each needs you; an agent should not create these.
- AWS account (a separate account for Shortlist, D33), region us-east-2, Bedrock model access for Claude Haiku 5.5 and Sonnet 5.5, and a monthly budget figure for the alarm (estimate: $15–45).
- SerpApi account (free tier) and its key, stored in Secrets Manager.
- Google Workspace: a Cloud project under your org, OAuth consent screen set to Internal, Calendar API enabled; and admin-console access in case Calendar must be marked Trusted.
- A domain or subdomain you control for SES receiving (an MX record), and the Gmail forwarding filter.
- A GitHub repository (private recommended: even with `data/private/` ignored, postings and decisions are personal).

### A7. Product decisions still open

1. **Board suggestions.** Should the agent suggest new company boards from companies similar to ones you approve? (Default: no, until the basics work.)
2. **Cover letters.** Always, only when the form asks, or never? (Default: only when the form has a cover-letter field or you request one.)
3. ~~**Daily volume.** A cap on new approval cards per day~~ Moot since D27 (2026-12-09): a card exists only for a posting you picked, so you set the volume yourself.
4. **Notifications.** How to be told about new cards and "Needs you" items: email digest, or just the tracker?
5. ~~**Rescue path.** May you add a posting by pasting a URL?~~ Resolved by D27 (2026-12-09): yes, by URL or pasted text. It is screened and scored, then joins the Jobs list.
6. **Demo data.** For the video, real applications with details blurred, or a fictional candidate?

### A8. A licence for the public repository — blocks nothing

The repository is public (D31) with no licence file, so others may read the code but have no right to reuse it. That is a valid choice. If reuse should be allowed, MIT is the usual pick for a portfolio project. The owner decides.

### A9. An AWS account and a deploy role — resolved 2026-12-10

Shortlist has its own member account in the owner's AWS Organization, reached through IAM Identity Center (no long-lived keys). CDK is bootstrapped in us-east-2, and `DeployAccessStack` is deployed: the GitHub OIDC provider, the deploy role, and a $50 monthly budget alarm. The `production` GitHub environment requires the owner's approval and accepts only `main`. See `infra/README.md`. To change the budget, edit `monthlyBudgetUsd` in `infra/lib/config.ts`.

## B. Technical items to resolve

| # | Item | Why it matters | How to resolve | Blocks |
|---|---|---|---|---|
| B1 | Is Typst PDF output byte-identical across platforms? Across runs on one machine it is (tested 2026-12-09, macOS arm64) | Approval binds to file hashes | Render in CI on the Lambda architecture and compare with a local render | M3 |
| B2 | ~~`templates/resume.typ` has never been compiled~~ Resolved 2026-12-09: it compiles and is covered by tests | | | |
| B3 | Does the Guardrails grounding *source* count toward billed text units? | Grounding cost ranges $0.30–4.30 a month | Read `usage` on one real call | M3 |
| B4 | Grounding threshold | 0.7 is a starting guess | Calibrate on fixtures: true rephrases vs fabricated ones | M3 |
| B5 | ~~Exact Bedrock inference-profile IDs for the 5.5 models~~ Resolved 2026-12-14 from `aws bedrock list-inference-profiles` in us-east-2, all `ACTIVE`: Haiku 5.5 `global.anthropic.claude-haiku-5-5` and `us.anthropic.claude-haiku-5-5`; Sonnet 5.5 `global.anthropic.claude-sonnet-5-5` and `us.anthropic.claude-sonnet-5-5`. The `us.` profiles route to us-east-1, us-east-2 and us-west-2; the `global.` profiles to any commercial Region. The scorer uses `global.` (D35, on Bedrock). **Still open: model access.** The account has not submitted Anthropic's first-use form (`get-use-case-for-model-access` answers that it was never filled in) and has no Marketplace agreement for either model, so no call can succeed yet. Submitting the form and accepting the offer are account changes for the owner | Needed in code; the deployed scorer cannot run without access | Owner: submit the use-case form in the Bedrock console (or `put-use-case-for-model-access`) and accept the model's offer | M2 |
| B6 | Sensitivity class of `calendar.app.created` | None for an Internal app; matters only if the app ever goes External | Cloud Console | — |
| B7 | Do ATS confirmation emails identify the role reliably? | Email-to-application matching | Collect real samples from Greenhouse, Lever, Ashby, Workday | M5 |
| B8 | AgentCore Evaluations pricing | Pricing page and Price List API disagreed | Re-check before enabling | M6 |
| B9 | Aurora cold start vs tracker first paint | 15–30 s resume would feel broken | Show a "waking up" state, or reconsider DSQL or DynamoDB | M4 |
| B10 | ATS polling limits | None are documented | Start at 6 h; watch for 429s | M2 |
| B11 | Embedding model and dimension | `postings.embedding` assumes 1024 | Choose when retrieval is built; may not be needed at this scale | M2 |
| B12 | ~~How "similarity ≥ 0.98" between expected and extracted text is measured~~ Resolved 2026-12-09: difflib's ratio over whitespace-split tokens (2 × matching tokens ÷ total tokens), with a hyphen at a line end joined to the next word and bullet glyphs dropped. Fixed by `tests/test_file_checks.py` | | | |
| B13 | Check 7 has no way to accept a deliberate correction. If the owner fixes a wrong title or date in the fact sheet, every later draft fails against the resumes approved before the fix | The owner would be blocked on every card for that employer | Let the owner acknowledge a correction on the Needs you card, recorded against the fact sheet version | M3 |
| B14 | ~~Check 8 measures pages on the PDF only~~ Checked by hand 2026-12-09: the owner opened a full-page tailored DOCX (about 60 of 62 estimated lines) in Microsoft Word and it was one page. Still not an automated check: a scripted read of Word's page count failed, so a DOCX that runs long in Word would not be caught by code | | | |
| B15 | Check 11 does not see text hidden behind a shape, placed off the page, or inside a PDF form object | Check 10 forbids the shapes and images this would need and the renderers produce none, but a file from elsewhere could carry them | Add position and form-object analysis if files ever come from outside the renderers | M6 |
| B16 | How screening and scoring are triggered per posting | They were the first states of the application workflow. With D27 they run before an application exists, so they need their own trigger | **Resolved 2026-12-14 (D37):** SQS → scoring Lambda. The poll Lambda queues each new or edited posting; the scoring Lambda screens and scores it, 3 attempts, then a dead-letter queue | M2 |
| B17 | A posting edited after the owner passed on it | A pass may no longer apply if the level, location or pay changed | Decide whether an edit clears `passed_at` or only flags the posting under the filter | M3 |
| B18 | ~~Where the posting's keyword list comes from~~ Resolved 2026-12-09: the tailoring call returns `posting_keywords` beside the selection, and code sorts them into the three groups (D29) | | | |
| B19 | ~~The tailoring step has never run against the live API~~ Resolved 2026-12-09: one live run on the example. The request was accepted, the first draft failed check 5, the one repair passed all checks, and the repair read the instructions and fact sheet from the cache | | | |
| B20 | One page is tight for the owner's history. After the layout was tightened on 2026-12-09 (10 pt, 0.5 in margins, smaller gaps, one line per degree) the private sample fits one page at 9 bullets with every section kept; before, it did not fit at any count | A draft that keeps every optional section has room for about 9 bullets | See how live drafts do. If 9 is too few, let the model drop projects or interests, or revisit D25. The Word file's page count is still unchecked (B14) | M1 |
| B21 | No prompt-injection screen in front of the model until M2 | Rule 7 calls for one. M1 relies on passing the posting as data, giving the model no tools, and the hard checks. **2026-12-14:** the screen and the scorer are built and tested against fakes (D35); **Deployed 2026-12-14** (`shortlist-guardrail`, version 1). A live run on three postings had no false positives, so strength stays HIGH (D35) | Keep calibrating on the daily runs: if real postings are blocked, record them and lower the strength | M2 |
| B23 | The largest input one `ApplyGuardrail` request accepts | **Answered 2026-12-14 from Service Quotas in us-east-2:** the content policy accepts up to 1,000 text units (1,000,000 characters) a request, and the Standard tier allows 200 text units a second. A posting is capped at 60,000 characters (60 units), so the 5,000-character pieces are far under both limits | Keep the pieces: they cost about 10% more for the overlap, and smaller inputs keep detection focused. Revisit only if a daily run nears 200 units a second | M2 |
| B22 | ~~Two things unconfirmed in us-east-2 (D33)~~ Resolved 2026-12-14. **Prices:** the Price List API gives the same unit prices in us-east-2 as in us-east-1 for every line of the cost estimate (`AmazonRDS`, `AWSLambda`, `AmazonStates`, `AmazonS3`, `awskms`, `AWSSecretsManager`, `AmazonBedrock`, `AmazonBedrockFoundationModels`); the figures are in `docs/architecture.md` §11. **AgentCore Identity:** available in Ohio; its API answers there (read-only list calls) and the Region service list includes it | | | |

## C. Settled (do not reopen without new evidence)

See [AGENTS.md](../AGENTS.md) §2–3 and [decisions.md](decisions.md).
