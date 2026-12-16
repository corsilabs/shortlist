# Job application agent: architecture

Status: v3, defaults accepted 2026-12-09; D27 (you pick which postings get a draft) added the same day. Companion docs: [decisions](decisions.md), [services](services.md), [data model](data-model.md), [build plan](build-plan.md), [open questions](open-questions.md).

**Changes from v2**
- **You submit every application yourself.** Agent-side submission is gone: AgentCore Browser, the `submit_application` tool, the CAPTCHA handoff and the submit idempotency key are all removed.
- **No Chrome extension in the MVP.**
- **The tailored resume is now the core artifact.** It is built from structured selections against a fact sheet, rendered deterministically to DOCX and PDF, and validated before you see it.
- **Discovery is ATS-first.** Company job boards are polled directly, and a Google Jobs search API is used only to find new boards.
- **Google Workspace, Internal OAuth app, Calendar scope only.** Mail still arrives by SES forwarding.
- **Every open item from v2 is now checked against primary sources** (§11).

## 1. Goal and metrics

Send as many high-quality job applications as possible. A person approves every application and submits it by hand.

| Metric | Definition | Why |
|---|---|---|
| **North star:** qualified applications per minute of your time | Submitted applications ÷ (review minutes + submit minutes), held at the quality floor | Your attention is the bottleneck, not AWS cost |
| Quality floor | Every resume passes the hard validation checks (§6); every claim cites a fact; the eval suite passes | Volume only counts if quality holds |
| First-draft approval rate | Approved on the first draft ÷ reviewed | Shows whether tailoring works |
| Revision approval rate, by deny reason | Approved after revision ÷ revised | Shows when a reason needs a prompt change rather than retries |
| Approve-to-submit lag | Time from approval to "Submitted" | Shows whether the Ready to submit step is the bottleneck |
| Response rate | Recruiter replies or interviews ÷ submitted | The outcome that matters |
| Cost per application | Tokens + Guardrails + Lambda + database, per submitted application | Guardrail metric. Estimated at about $0.15–0.30 (§10) |

## 2. Principles

1. **Deterministic outside, agentic inside.** Step Functions owns the sequence, retries, waits and every branch. Models only select, rephrase, classify and extract.
2. **A person approves and submits.** Nothing leaves the system except files you download and submit yourself. An unanswered approval expires.
3. **Approval binds to an exact artifact.** You approve a hashed manifest. The hash covers the resume selection JSON, the cover letter and the answers. Any change produces a new hash, which needs a new approval.
4. **Models never write facts.** Employers, titles, dates, education and contact details are copied from the fact sheet by the renderer. The model only chooses and orders fact IDs and lightly rephrases them.
5. **Every claim is traceable and checked by code.** Every bullet and every summary sentence cites fact IDs. Deterministic checks run first; model-based grounding is a second layer.
6. **All outside text is untrusted.** Postings and recruiter email pass a prompt-injection screen before any model sees them.
7. **Code, not models, fills attestations.** Work authorization, sponsorship, salary and demographic answers come from your profile.
8. **Least privilege on Google.** The app holds one Calendar scope and no mail-reading scope.

## 3. System overview

```mermaid
flowchart LR
  subgraph Discovery
    SERP[SerpApi Google Jobs<br/>daily, free tier] --> RES[Apply-link resolver]
    RES --> CB[(company_boards)]
    CB --> POLL[ATS pollers<br/>Greenhouse · Lever · Ashby<br/>6 h, ETag]
    POLL --> SQ[Scoring queue<br/>SQS + DLQ, D37] --> SCR[Injection screen] --> FIT[Fit score<br/>Sonnet 4.6 for now, D38]
  end
  subgraph Workflow["Step Functions Standard (one execution per application)"]
    TAI[Tailor<br/>AgentCore Runtime, Sonnet 5.5]
    TAI --> VAL[Validate<br/>code checks + grounding]
    VAL --> REN[Render DOCX + PDF<br/>hash]
    REN --> WAIT{{Await approval}}
    WAIT --> RTS{{Ready to submit}}
  end
  subgraph UI["Tracker (Amplify + Cognito)"]
    J[Jobs]
    Q[To be approved]
    R[Ready to submit]
    NY[Needs you]
  end
  FIT --> J
  J -- you pick --> TAI
  WAIT <--> Q
  RTS <--> R
  VAL -. fails after repair .-> NY
  GM[Gmail filter] --> SES[SES inbound] --> EM[Email triage<br/>Haiku 5.5]
  EM -- confirmation --> RTS
  EM --> GW[AgentCore Gateway + Cedar] --> CAL[Google Calendar<br/>'Job search' calendar]
  ID[AgentCore Identity<br/>Internal OAuth app] -.-> GW
  Workflow --- DB[(Aurora Serverless v2<br/>auto-pause, pgvector)]
  REN --> S3[(S3: manifests, files)]
```

## 4. Application lifecycle

Steps 1–5 run per posting, before any application exists. An application, and its one Step Functions Standard execution, starts when you pick a posting (step 6, D27). The execution ARN is the correlation ID: it serves as the AgentCore session ID and is recorded on the manifest.

| # | State | Implementation | On failure or edge case |
|---|---|---|---|
| 1 | Discover boards | Daily EventBridge job runs a few saved Google Jobs queries on SerpApi (free tier: 250/month, 1–2 pages per query). A resolver extracts the ATS and board token from each apply URL and adds it to `company_boards` | Unrecognized ATS → posting is stored as "manual source" and goes straight to fit scoring |
| 2 | Poll boards | Every 6 h (±30 min jitter) per Greenhouse, Lever or Ashby board; SmartRecruiters and Workable daily. `If-None-Match` with the stored ETag, gzip, one request per host at a time, ≥1 s apart. Each new or edited posting goes on the scoring queue (D37) | 429/5xx → honor `Retry-After`, back off 1/5/30 min, kept on the board between runs. A posting missing from 2 good fetches → **posting closed**. One board's failure does not stop the others |
| 3 | Detect change | New = unseen ID. Edited = `updated_at` changed (Greenhouse) or the content hash changed (Lever, Ashby). Full description fetched only for new or edited postings. Greenhouse questions fetched with `?questions=true` | Duplicate across sources (company + req ID + URL) → stop |
| 4 | Injection screen | Guardrails prompt-attack filter on exactly the text the scorer will read (D35). Excluded companies are dropped before this step | Blocked → Closed: unsafe posting. Screen unavailable → not scored; the queue tries it 3 times, then moves it to the dead-letter queue |
| 5 | Fit score | Claude (Sonnet 4.6 until AWS opens Haiku 5.5 to the account, D38) extracts requirements and knockout questions and scores fit against your profile. Code keeps the score below the threshold for a deal breaker, a missing must-have or pay under your minimum (D35) | Below threshold → left out of the Jobs list (visible under a filter, and still pickable). Invalid reply → one repair, then not scored; the queue tries it 3 times, then moves it to the dead-letter queue |
| 6 | Pick | The posting appears in the tracker's **Jobs** list with its score and rationale. **Pick** creates the application and starts the execution; **Pass** records a reason on the posting and removes it from the list. You can also add a posting by URL or pasted text; it is screened and scored first | Not picked → no application and no draft. The posting leaves the list when it closes |
| 7 | Tailor | AgentCore Runtime agent (Sonnet 5.5; Opus 5.5 only if evals justify it), invoked by `arn:aws:states:::aws-sdk:bedrockagentcore:invokeAgentRuntime`. Output: **resume selection JSON** (fact IDs, order, light rephrasing, skill IDs, cited summary), cover letter with fact citations, and answers to the posting's questions. Fact sheet and instructions are prompt-cached | Timeout → retry once → Needs you |
| 8 | Validate | Hard checks from §6, then contextual grounding on rephrased text, section by section (5,000-character response limit) | Hard fail → **one automatic repair** with the failures as instructions → still failing → Needs you, with Approve disabled |
| 9 | Render | One Python Lambda: DOCX via python-docx with fixed zip timestamps; PDF via Typst with a fixed timestamp, no ligatures, an embedded font and tagging. Canonical JSON is hashed; both files are stored in S3 under that hash. Render-twice check | Render mismatch → Needs you |
| 10 | Manifest | S3: posting snapshot and hash, selection JSON, files, cover letter, answers, claim→fact map, keyword report, validation results. Aurora row with status `to_be_approved` | — |
| 11 | Await approval | Lambda `.waitForTaskToken`, `TimeoutSeconds` = posting close date or 14 days. The tracker API holds the token | Timeout → Expired. Posting closed while waiting → Closed: posting closed |
| 12 | Route decision | Choice state on the decision payload | See §5 |
| 13 | Ready to submit | Second `.waitForTaskToken`. The card shows the apply link, both resume files, the cover letter and copy buttons for each answer. If the posting changed since drafting, a banner says so | Closed by your **"I submitted"** click, or by a matched ATS confirmation email. Posting closed → Closed: posting closed |
| 14 | Submitted | Status `submitted`, with the submit timestamp and the confirmation email (if any) attached | Later email events move it on (§7) |

## 5. Tracker and approval queue

### Sections

**Jobs** · **To be approved** · **Ready to submit** · **Needs you** · **Submitted** · **Interviewing** · **Closed** (with reason: denied, expired, unsafe, posting closed, rejected by employer)

### The Jobs list

Open postings at or above the fit threshold that you have neither picked nor passed on, sorted by fit score and then closing date. Each row shows the role, company, location, fit score with its rationale, closing date and a link to the raw posting.

| Action | Reason required | Outcome |
|---|---|---|
| Pick | — | An application is created and drafted (about a minute), then appears under To be approved |
| Pass | One of: wrong level, location, pay, company | The posting leaves the list. Reason feeds the fit scorer |
| Add a posting | — | A URL or pasted text is screened and scored, then joins the list |

Picking is not approving: the draft still needs its own approval. A filter shows postings below the threshold and ones you passed on, so either can be rescued.

### What an approval card shows

- **Basics:** role, company, fit score, closing date, the short manifest hash, and a link to the raw posting (not only the agent's summary).
- **Resume diff against your base resume, built from the data.** The base resume is itself a selection, your general-purpose one (D28), so bullets are matched by fact ID and not by wording:
  - bullets added, removed and reordered
  - a word-level diff of each rephrased bullet against its fact
  - skill changes
- **Keyword report**, in three groups:
  - terms in the posting that your draft covers
  - terms you have but the draft leaves out, including a skill the draft lists under a different name than the posting uses
  - terms you lack, shown as gaps and never added
- **Validation:** results and warnings (dropped roles, gaps the selection creates, uncited phrases).
- **Extracted-text preview** of what an ATS parser will see.
- **Cover letter, and answers to the posting's questions:** attestation answers are labeled "from your profile". Knockout questions are highlighted, because those are what actually auto-reject.
- **After a revision:** a "Revised" tag and a diff against the denied version.

### Decisions

| Decision | Reason required | Outcome |
|---|---|---|
| Approve | — | Moves to Ready to submit |
| Deny: the job | One of: wrong level, location, pay, company | Closed. Reason feeds the fit scorer. Rarer now that you pick jobs first (D27); kept for when the draft or a changed posting shows the job is wrong |
| Deny: the draft | One of: inaccurate claim, overstated, missing experience, not my voice, wrong answer, other. A note is required for "inaccurate claim" and "other"; may flag specific bullets | First denial: **automatic revision** using your reason, note and flagged bullets (rule: remove or rewrite, never add claims). The revision is validated again and returns to the queue. Second denial: Closed |

### Mechanics

- Approve and deny call `SendTaskSuccess` with a decision payload. These calls are idempotent per manifest.
- Resume files can be downloaded only from an approved manifest whose hash matches. This is the "approval binds to an artifact" guarantee now that there is no automated submit.
- The revision count is stored with the application. A validation repair and a review revision are counted separately: at most one of each.
- Keyboard shortcuts: `A` approve, `D` deny, number keys choose a reason, `S` marks Ready to submit cards as submitted.
- Sort order: fit score, then closing date.

### Decision record (Aurora `review_decisions`)

`application_id, execution_arn, manifest_hash, revision, decision, reason_code, note, flagged_claim_ids, seconds_on_card, decided_at`

A separate table, `submissions`, records `application_id, manifest_hash, file_chosen (docx|pdf), submitted_at, confirmed_by (click|email), seconds_to_submit`.

Every denied draft is added to the eval dataset with its reason and the revision that followed.

## 6. Resume tailoring (core)

### Fact sheet

A versioned YAML or JSON file in S3, and the single source of truth. It holds:
- roles: employer, title, location and dates
- bullets, each with a stable `fact_id`, its skill IDs and its numbers
- skills, each with aliases and a first-used date
- education, certifications, leadership, interests and contact details

It follows the JSON Resume shape, with IDs added.

### What the model may output

Only:
- a selection of fact IDs and their order
- a light rephrase of each selected bullet
- skill IDs
- a 2–3 sentence summary in which every sentence cites fact IDs

The model never outputs employers, titles, dates, education or contact details. To use the posting's terminology, it may swap in a skill alias that the fact sheet declares, but only for skills you actually have.

### Format

Single column with standard section headings. Contact details sit in the body at the top, never in a header or footer. No tables, text boxes, images or icons. Each file is under 2.5 MB. Both DOCX and PDF are generated: DOCX is the default for Workday, iCIMS and unknown parsers; either works for Greenhouse, Lever and Ashby. The card recommends one.

### Hard checks

A failed check blocks the draft and triggers one repair.

1. The JSON passes its schema, and every fact ID exists under the right employer or project. Each employer appears once.
2. Employer, location, and every title held there with its dates match the fact sheet exactly. No title is left out.
3. Rephrased bullets keep every number exactly and add no technology beyond that fact's skills and aliases.
4. Skills come only from the fact sheet or its aliases.
5. Every summary sentence cites a fact and passes check 3.
6. Education, certifications, leadership, interests and contact details match exactly.
7. Titles and dates match every previously approved version. A job that was current when approved may have ended since, and a new title may be added; nothing already approved may be renamed, removed or re-dated.
8. Page count is at most 1 (configurable). Measured on the PDF; a DOCX has no page count until a word processor lays it out.
9. Text extracted from the PDF and the DOCX matches the expected text at ≥ 0.98 similarity (token-level ratio; whitespace and line wrapping ignored). There are no `U+FFFD` or `(cid:` artifacts, and the name and email appear in the first 300 characters.
10. Layout lint: no tables, text boxes, images or header/footer content; fonts are embedded; the PDF is tagged.
11. No hidden text: no tiny or light-colored text, no text in an invisible mode, no zero-width characters, and no keyword lists in the metadata.
12. Rendering twice produces identical hashes.
13. Every fact, skill, leadership entry and interest the owner marked `must_include` is on the resume (D30).

After the hard checks, a **grounding layer** runs Guardrails contextual grounding (Standard tier, threshold around 0.7, calibrated by evals) on each rephrased bullet and on the cover letter, section by section.

## 7. Inbound email and calendar

### Email

1. A Gmail filter forwards recruiter and ATS mail to an SES receiving address. This includes the confirmation senders, such as Greenhouse and Lever no-reply addresses. The app never holds a mail-reading scope.
2. SES saves each message to S3 and triggers a Lambda function. The function runs a prompt-attack screen on the body.
3. Haiku 5.5 classifies the message as one of:
   - application received
   - rejection
   - interview request
   - scheduling confirmation
   - assessment
   - other

   It also extracts the date, time, time zone, people and meeting link.
4. **"Application received"** emails are matched to a Ready to submit card by company, role and time window. A match closes that card as Submitted, confirmed by email.
5. Other emails update the status: Submitted → Interviewing, or Closed: rejected by employer.

### Calendar

A **confirmed** interview time creates an event through a Gateway tool. The Google scope is `calendar.app.created`, so the app can write only to calendars it created itself; it uses a single "Job search" calendar. The Cedar policy also requires that the event has **no attendees** and comes from a classified, screened email.

An unconfirmed proposal, such as "are any of these times good?", becomes a Needs you card instead.

### Google Workspace OAuth

- **App setup.** A Google Cloud project owned by your Workspace org, with the consent screen's user type set to **Internal**:
  - Google doesn't need to verify the app.
  - The 100-user cap and the 7-day refresh-token expiry that apply in Testing mode don't apply to Internal apps.
- **Admin console.** If Calendar API access is restricted for your org, mark the app **Trusted**. Don't use domain-wide delegation.
- **AgentCore Identity setup:**
  - Configure Google as a credential provider using user federation.
  - Pass `customParameters` with `access_type=offline` and `prompt=consent`. The AWS quickstart omits both.
  - Use one standalone workload identity with a fixed user ID.
  - Host a small HTTPS callback for the one-time consent. It calls `CompleteResourceTokenAuth`.
- **Background jobs** call `GetWorkloadAccessTokenForUserId` and then `GetResourceOauth2Token` with `forceAuthentication=false`.
- **Revoked or lapsed token.** A Google `invalid_grant` error means the token was revoked or went unused for 6 months. It raises a Needs you card that re-runs consent with `forceAuthentication=true`.
- **Never request `cloud-platform` on this client.** Workspace session-control policies apply to apps that do.

## 8. Components

| Layer | Service | Role | Status vs v2 |
|---|---|---|---|
| Discovery | SerpApi (free tier) or JSearch BASIC; Lambda pollers per ATS; `company_boards` table; SQS scoring queue and scoring Lambda (D37) | Find boards; poll postings; screen and score each new or edited posting | **New** |
| Orchestration | Step Functions Standard, EventBridge Scheduler | Lifecycle, waits (≤ 1 year), branches, retries | Kept |
| Agent runtime | AgentCore Runtime (versioned endpoints), called via the SDK integration | Tailoring agent | Kept; Browser tasks removed |
| Models | Bedrock: Haiku 5.5 (score, email), Sonnet 5.5 (tailor), Opus 5.5 if evals justify it; `global.` inference profiles; prompt caching | Tiered models | **Changed:** batch is not available on 5.5 models; caching is the main cost lever |
| Tool boundary | AgentCore Gateway + Cedar policy | Calendar write; tracker write; career KB and tracker exposed over MCP | **Narrowed:** no submit tool |
| Identity | AgentCore Identity (Internal Google app, Calendar only), Cognito | Google OAuth; tracker sign-in | **Changed:** Workspace Internal app |
| Grounding | Deterministic resume checks (Lambda) + Guardrails contextual grounding (Standard tier) + prompt-attack filter | Claim verification; injection screening | **Changed:** code checks come first |
| Rendering | Python Lambda: python-docx + Typst (zip of about 40 MB, no LibreOffice) | Deterministic DOCX and PDF | **New** |
| Knowledge | Fact sheet (versioned, S3) + pgvector retrieval | Fact sheet is the source of truth; retrieval only aids selection | Kept |
| Data | Aurora Serverless v2 PostgreSQL, **min 0 ACU (auto-pause)**, Data API, no RDS Proxy; S3; schema by versioned migrations (D36) | Tracker, decisions, embeddings, files | **Changed:** auto-pause; cold start about 15 s |
| Email | SES inbound, S3, Lambda | Status updates, submission confirmation, interview detection | Kept; confirmation matching added |
| UI | Amplify + Cognito | Tracker, Jobs list, approval queue, Ready to submit | Kept; new sections |
| Evals | AgentCore Evaluations + a job in the GitHub Actions deploy workflow | Suite gates deploys; online sampling | Changed (D32) |
| Observability | CloudWatch, X-Ray/ADOT, Bedrock invocation logging (KMS, retention) | One trace per application | Kept |
| Security | KMS, Secrets Manager, CloudTrail, IAM least privilege | — | Kept |
| IaC | CDK, deployed by GitHub Actions through OIDC | Everything, including the guardrail tier (`tierConfig` on every update) | Changed (D32) |
| Removed | AgentCore Browser, `submit_application`, submit idempotency key, Chrome extension | — | **Removed** |

## 9. Decision log

| # | Decision | Status |
|---|---|---|
| D1 | Step Functions outer workflow with agentic steps inside | Kept |
| D2 | Tiered Claude models | Kept: Haiku 5.5 / Sonnet 5.5; Opus 5.5 by evals. Scoring runs on Sonnet 4.6 until AWS opens the 5.x models to the account (D38) |
| D3 | Grounding gate | **Changed:** deterministic checks first, then Standard-tier grounding per section |
| D4 | AgentCore Browser for submission | **Removed** |
| D5 | AgentCore Identity for Google | **Changed:** Internal Workspace app, Calendar scope only, explicit offline and consent parameters |
| D6 | Aurora + pgvector | **Verified:** auto-pause to 0 ACU, about $2–15 a month idle |
| D7 | SES inbound via Gmail forwarding | Kept, now for least privilege rather than to avoid a Google security assessment (Internal apps don't need one) |
| D8 | Knowledge Bases | Narrowed to retrieval for selection |
| D9 | Amplify + Cognito tracker | Kept |
| D10 | CDK | Kept |
| D11 | Hashed manifest approval | **Changed:** the hash covers the resume selection JSON plus the other content; files are downloadable only from an approved, hash-matching manifest |
| D12 | Earned autonomy | Removed in v2 |
| D13 | Deny reasons: fixed list + note; job vs draft | Kept |
| D14 | Draft denial → one automatic revision, then close | Kept |
| D15 | Unanswered approval expires | Kept |
| D16 | Calendar auto-write to a dedicated calendar, no attendees, confirmed times only | Kept; now also enforced by Google through `calendar.app.created` |
| D17 | Eval suite gates deploys | Kept |
| D18 | North star | **Changed:** counts review time plus submit time |
| D19 | Manual submission, no extension in the MVP | **New** |
| D20 | ATS-first discovery; a search API only finds boards | **New** |
| D21 | Submission confirmed by your click or by a matched email | **New** |
| D22 | Resume = structured selection over the fact sheet; facts copied by the renderer, never generated | **New** |
| D23 | Deterministic DOCX + PDF rendering (python-docx + Typst), hash-stable | **New** |
| D24 | Validation failures get one automatic repair; if it still fails, the card goes to Needs you with Approve disabled | **New** (resolves v2 open question 3) |
| D25 | Resumes are at most one page (owner, 2026-12-09; first accepted as two) | **New** |
| D26 | Roles at one employer print as one block: every title with its own dates, one shared bullet list | **New** |
| D28 | The base resume is a selection file; the diff compares selections by ID | **New** |
| D30 | The owner can mark a fact, skill, leadership entry or interest `must_include`; hard check 13 enforces it | **New** |
| D31 | Build in AWS from here on, to an enterprise standard, in a public repository with protected `main` and CI | **New** |
| D32 | Deploys run on GitHub Actions and reach AWS through OIDC; replaces CDK Pipelines | **New** |
| D33 | Region us-east-2 (Ohio) instead of us-east-1 | **New** |
| D34 | Dependabot dev-tool minor and patch updates auto-merge; monthly, with a 7-day cooldown | **New** |
| D35 | Screen the exact text the scorer reads, then score; code can only lower the model's score | **New** |
| D36 | DataStack: versioned SQL migrations applied by a custom resource through the Data API; one documents bucket; a data key the read-only roles cannot use | **New** |
| D37 | Postings reach the scorer through an SQS queue and a scoring Lambda; the poll Lambda calls no model. Built as `IntakeStack` (2026-12-14); schedule on since 2026-12-16 | **New** (resolves B16) |
| D38 | Score with Sonnet 4.6 until AWS opens the Claude 5.x models to the account (quota 0, increase refused). Eval pass^3 1.00 (Haiku 5.5 0.94, Haiku 4.5 0.62). Measured live: about $0.011 a posting, about $14 a month | **New** |
| D39 | A $50 monthly limit: code stops scoring at $35 of counted spend; AWS Budgets denies Bedrock and queueing at $45 actual; the budget emails at $40 and on a forecast over $50 | **New** |
| D29 | M1 calls the Claude API directly behind a `DraftingModel` interface; Bedrock through AgentCore remains the deployed path | **New** |
| D27 | You pick which postings get a draft from a Jobs list; nothing is drafted automatically (owner, 2026-12-09) | **New** |

## 10. Cost estimate (us-east-2 prices, checked 2026-12-14)

The system deploys to us-east-2 (D33). The estimate was first priced in us-east-1 on 2026-12-09. On 2026-12-14 the AWS Price List API gave the same unit price in us-east-2 for every line below, so the figures stand for Ohio (B22, §11).

Workload: about 1,300 postings scored and about 170 tailored drafts a month. The 170 assumed every qualifying posting was drafted; now that you pick (D27), tailoring and grounding scale with your picks and these totals are an upper bound.

| Line | Low | Central | High |
|---|---|---|---|
| Scoring (Sonnet 4.6 for now, D38, measured live at about $0.011 a posting; on Haiku 5.5: $0.60 / $1.00 / $1.50) | $8.40 | $14.30 | $21.40 |
| Tailoring (Sonnet 5.5) | $10.40 | $17.20 | $21.50 |
| Contextual grounding | $0.30 | $2.00 | $4.30 |
| Prompt-attack screening | $0.60 | $0.60 | $1.20 |
| Aurora (auto-pause, 1 GB) | $1.90 | $7.30 | $14.50 |
| Step Functions | $0.20 | $0.25 | $0.40 |
| AgentCore Runtime, Gateway and Identity | $0.50 | $1.00 | $2.00 |
| Customer-managed KMS key and the database secret | $1.40 | $1.40 | $1.40 |
| **Total** | **≈ $24** | **≈ $44** | **≈ $67** |

The owner's limit is $50 a month (D39), so the high case cannot happen: code stops scoring at $35 of counted spend, and AWS Budgets shuts Bedrock off at $45. Tailoring (M3) must share that count.

- **Prompt caching** of the fact sheet and instructions cuts the tailoring input cost by about two-thirds.
- **`global.` profiles** cost about 9% less than `us.` profiles.
- **SerpApi's free tier** covers discovery.
- **CloudWatch, S3 and Lambda** add less than $5 in total.

## 11. Verification status (checked 2026-12-09)

| Item | Result |
|---|---|
| SearchAPI.io free searches | **Unknown.** Pricing page says "100 free searches" with no renewal terms; treat it as a one-time trial. Paid plan is $40/month. Not needed: SerpApi's free tier (250/month) is used instead |
| SerpApi | Confirmed: 250 free searches a month; $25 for 1,000. One Google Jobs search returns one page of 10 results; cached (1 h) and failed searches are free |
| JSearch | Confirmed: free plan of 200 requests a month with a hard cap; $25 for 10,000 |
| Greenhouse board API | Rate limit not stated; no auth needed; ETag with 304 responses verified live; `updated_at` available; data is live |
| Lever postings API | No limit stated; robots.txt asks for 1 s between requests; Lever's README allows third-party scraping; ETag with 304 responses; no `updatedAt` field, so a content hash detects edits |
| Ashby posting API | No limit or terms stated; cached at most 60 s at the CDN edge; ETag with 304 responses; `publishedAt` only |
| SmartRecruiters / Workable | Work without auth, but SmartRecruiters' robots.txt disallows bots: poll only the companies you target, once a day |
| Google Workspace Internal app | Confirmed: no verification, no security assessment, no 7-day token expiry |
| `calendar.app.created` | Allows creating secondary calendars and managing events on them. Sensitivity class is not published; it doesn't matter for an Internal app |
| AgentCore Identity offline access | **Not automatic.** `access_type=offline` must be set, and `prompt=consent` should be |
| Aurora Serverless v2 idle cost | Confirmed: scales to 0 ACU; resumes in about 15 s (30 s or more after 24 h paused); about $2–15 a month idle. RDS Proxy and open connections prevent pausing |
| Ohio prices (B22, checked 2026-12-14) | **Same as us-east-1** for every line in §10, from the Price List API: Aurora Serverless v2 $0.12 per ACU-hour, storage $0.10 per GB-month, I/O $0.20 per million, backup beyond the free allowance $0.021 per GB-month, Data API $0.35 per million requests; Lambda (arm64) $0.0000133334 per GB-second and $0.20 per million requests; Step Functions $0.025 per 1,000 transitions; S3 Standard $0.023 per GB-month; KMS $1 per key a month and $0.03 per 10,000 requests; Secrets Manager $0.40 per secret a month; Guardrails content filters $0.15 and grounding $0.10 per 1,000 text units; Haiku 5.5 $0.10 / $0.50 and Sonnet 5.5 $2.00 / $10.00 per million input / output tokens through `global.` (10% more through `us.`). AgentCore was not re-priced |
| AgentCore Identity in Ohio (B22, checked 2026-12-14) | **Available.** Its control-plane API answers in us-east-2 (read-only calls: the token vault, workload identities, OAuth2 credential providers), and the Systems Manager Region service list includes `bedrock-agentcore` for us-east-2 |
| Claude on Bedrock | Haiku, Sonnet and Opus 5.5 available in us-east-1 and us-east-2 (D33) through `us.` or `global.` profiles only. **No batch inference for 5.5 models** |
| Global profile IAM (checked 2026-12-14) | A `global.` profile needs `bedrock:InvokeModel` on three resources: the profile in the source Region, the source-Region model through that profile, and the Region-less `arn:aws:bedrock:::foundation-model/...` (evaluated with `aws:RequestedRegion` `unspecified`). `ApplyGuardrail` on a Standard-tier guardrail also needs the guardrail profile in each destination Region (us-east-1, us-east-2, us-west-2 for `us.guardrail.v1:0`) |
| Account quotas (checked 2026-12-16) | Lambda concurrency 10, so no function can reserve concurrency. Haiku 5.5 tokens per minute: 0 applied through both `global.` and `us.`, in us-east-2 and us-east-1 (10 million is AWS's default, not this account's value). The increase was refused on 2026-12-16 on account history, so scoring uses Sonnet 4.6, which has 6 million through `global.` (D38). Every Claude 5.x quota is 0; the 4.x models (Haiku 4.5, Sonnet 4.5 and 4.6, Opus 4.5 and 4.6) have defaults |
| Step Functions to AgentCore | The optimized integration is for the harness only. A Runtime agent is invoked through the GA SDK integration. `.waitForTaskToken` waits up to 1 year on Standard workflows |
| Guardrails grounding | Can run standalone through `ApplyGuardrail`. Response limit is 5,000 characters, so check per section. The Standard tier needs a cross-Region profile, and an update without `tierConfig` resets the guardrail to Classic |
| ATS resume formats | Greenhouse and Lever accept both PDF and DOCX. Greenhouse lists tables, columns and headers/footers as parse breakers. The idea that ATSs auto-reject on keyword score is mostly a myth; knockout questions are the real filter |

**Still open:**
- whether SearchAPI's free searches renew (moot unless SearchAPI is used)
- the sensitivity class of `calendar.app.created` (shown in the Cloud Console)
- whether Typst PDF output is byte-identical across platforms (test it in CI)
- whether the grounding source counts toward billed text units

## 12. Defaults (accepted 2026-12-09)

Accepted as proposed on 2026-12-09.

1. **Fit threshold:** 60/100. Postings at or above it appear in the Jobs list for you to pick or pass on (D27, which replaced automatic drafting). Postings below it stay visible under a filter so you can rescue one and retune the threshold.
2. **Expiry:** an unapproved card expires at the posting's close date, or after 14 days if the posting has none. A Ready to submit card has no expiry; it closes when the posting disappears from the board.
3. **Calendar:** confirmed times are added automatically (D16); proposed times go to Needs you.
4. **Page limit:** at most 1 page. Accepted as 2 pages; the owner changed it to 1 later on 2026-12-09.
5. **Default file:** DOCX unless the ATS is Greenhouse, Lever or Ashby, where PDF is the default.
6. **Discovery queries:** you write the 5–8 saved Google Jobs queries. Should the agent suggest new boards from companies similar to the ones you approve?
