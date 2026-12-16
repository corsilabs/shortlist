# Handoff brief for AI agents and contributors

Read this file first. It tells you what the project is, which decisions are settled, what you must never do, and what to build next.

## 1. The project in one paragraph

A single person (the owner) is building an AWS-native job-application system as a forward deployed engineer portfolio project, to be shown in a video walkthrough. The system finds postings, tailors a resume and cover letter to each, and tracks applications. The owner approves every draft on a tracker and submits every application by hand. The stated goal is "send as many high quality job applications as possible"; the design reads that as *applications per minute of the owner's attention, at a fixed quality floor*.

## 2. Non-negotiable rules

These are settled. Do not redesign around them, and do not propose features that break them.

1. **No automated submission.** The system never fills or submits an employer's application form. No browser automation against ATS sites.
2. **No evasion.** Never design or implement CAPTCHA solving, bot-detection evasion, hidden resume text, keyword stuffing, or "make it undetectable as AI" features. The owner's original request for AI-detection evasion was deliberately reframed as *authenticity through grounding plus human approval*.
3. **A person approves every application.** An unanswered approval expires. There is no auto-approve, no timeout-means-yes, and no "earned autonomy" tier in this version.
4. **Models never write facts.** Employers, titles, dates, education, certifications and contact details are copied from the fact sheet by code. The model outputs fact IDs, an order, light rephrasing and a cited summary, nothing else.
5. **Every claim cites a fact ID, and code enforces it.** Prompt instructions are not a control. The hard checks in `docs/architecture.md` §6 are.
6. **Code fills attestations.** Work authorization, sponsorship, salary expectations and demographic answers come from the owner's profile file, never from a model.
7. **All outside text is untrusted.** Postings and inbound email pass a prompt-injection screen before a model reads them, and the drafting agent has no side-effecting tools.
8. **Approval binds to a hash.** Files can be downloaded only from an approved manifest whose hash matches. Any content change means a new manifest and a new approval.
9. **Least privilege on Google.** One Calendar scope (`calendar.app.created`). No Gmail read scope. No domain-wide delegation.
10. **Personal data stays out of git.** The real fact sheet and profile live in `data/private/` (git-ignored) and in S3. Only fictional examples are committed.

## 3. Decisions the owner has made (verbatim where it matters)

- Human in the loop: "on the interface of my tracker, there is a 'to be approved' section where i can approve or deny the results. if I deny, i should specify the reason why."
- A denied draft: "Regenerate once." A second denial closes the item.
- Submission: manual. "we dont even need to make a chrome extension for now I can manually submit answers and resume, the big item is a tailored resume to the job with the tracking board."
- Which jobs get a resume: the owner picks. "it may be nice to have the ability to manually select from a list of jobs that are qualified enough, and at an instant make my resume and add it to the tracker to apply." Nothing is drafted automatically (D27).
- Account: Google Workspace (not consumer Gmail).
- Engineering standard, 2026-12-10: "as a rule going forwards, we can build everything in aws and begin to leverage that architecture. i want to be as thorough as possible as if we were launching an enterprise grade application (even though i know this is overkill), like using CI/CD." The repository is public (D31).
- Defaults accepted on 2026-12-09: postings below fit 60/100 are left out of the Jobs list; unapproved cards expire at the posting's close date or after 14 days; resumes at most 1 page (the owner changed this from 2 later the same day); DOCX by default except on Greenhouse, Lever and Ashby, where PDF is the default; confirmed interviews are added to the calendar automatically.

Everything else in `docs/decisions.md` was proposed by the design work and not objected to. Treat those as the current plan, open to challenge with evidence.

## 4. Where things are

| You want | Read |
|---|---|
| The whole design | `docs/architecture.md` |
| Why a choice was made, and what was rejected | `docs/decisions.md` |
| How a service is configured and what bites | `docs/services.md` |
| Tables, manifest, states | `docs/data-model.md` |
| What to build, in what order | `docs/build-plan.md` |
| What is blocked on the owner | `docs/open-questions.md` |
| Sources for any factual claim | `reports/` (synthesised) and `research_notes/` (raw, with URLs) |

## 5. How much to trust the facts

Prices, limits and API behaviour were checked against primary sources on **2026-12-09** and are summarised in `docs/architecture.md` §11. They will drift. Before you build against a number, re-check it. Items known to be unverified are listed in `docs/open-questions.md` §B.

Three findings contradict common assumptions, so do not "correct" them back:
- Claude 5.5 models on Bedrock have **no batch inference** and no in-Region option in us-east-1 or us-east-2; use `global.` or `us.` inference profiles.
- The Step Functions optimized AgentCore integration is for the **harness** only. A custom Runtime agent is called through the AWS SDK integration.
- AgentCore Identity does **not** request Google offline access by default.

## 6. Conventions

- **Language:** Python 3.12 for Lambdas and the agent; TypeScript for CDK and the web app.
- **IaC:** AWS CDK, one stack per concern (data, workflow, agent, email, web, pipeline). Everything is in code, including the Guardrail tier.
- **Region:** us-east-2 (Ohio), D33. The design docs were first written for us-east-1, and their prices still are.
- **IDs:** fact IDs are stable, human-readable slugs (`acme-2023-latency`). Never renumber them; approved resumes reference them.
- **Determinism:** rendering must be byte-stable. Fixed timestamps, canonical JSON (sorted keys, UTF-8, no insignificant whitespace) before hashing.
- **Tests first for validators.** Each hard check gets a failing fixture before the check is written. These fixtures seed the eval suite.
- **Secrets:** Secrets Manager only. Never commit keys, and never echo them into logs or chat.
- **Docs:** when a decision changes, update `docs/decisions.md` and the architecture doc in the same change.
- **Workflow:** follow `CONTRIBUTING.md`. Branch from `main`, open a pull request, and let CI pass; never push to `main`. The repository is public, so treat every commit as published.
- **Progress:** every pull request updates §7 below in the same change, or its description has a line `Progress: no change - <why>`. The `Progress recorded` check (`tools/progress_check.py`) enforces it; Dependabot is exempt.

## 7. Where we are, and what to build next

**As of 2026-12-16.** Every pull request updates this section, or says in its description why progress did not change (§6, Progress). It is what a fresh session reads to start in the right place.

### Done

- **M1, the local resume pipeline,** is built: fact sheet → model selection → 13 hard checks → byte-stable DOCX and PDF, with one automatic repair. It closes when the owner judges a resume tailored to a real posting sendable. That review is still open with the owner.
- **AWS and CI/CD** (D31–D34) are in place:
  - a separate `shortlist` account in us-east-2;
  - GitHub Actions deploys through OIDC after the owner approves in the `production` environment;
  - pull requests show a read-only `cdk diff`.
- **Deployed stacks:**
  - `shortlist-deploy-access`: deploy roles and the budget alarm;
  - `shortlist-guardrail`: the prompt-attack screen. Read its ID and version from the stack outputs.
  - `shortlist-data` (D36, 2026-12-14): Aurora Serverless v2 PostgreSQL that pauses at 0 ACU, reached through the Data API; the documents bucket; a data key the read-only roles cannot use; versioned migrations. About $1.50 a month idle. The 15 boards are seeded (`shortlist seed-boards`).
  - `shortlist-intake` (D37, deployed 2026-12-14): the poll and scoring Lambdas, the scoring queue and its dead-letter queue, two alarms and the 6-hourly schedule, shipped off. About $0.60 a month.
- **M2 so far:**
  - pollers for Greenhouse, Lever and Ashby;
  - the injection screen;
  - the Haiku fit scorer (D35). Code caps the score, code counts years of experience, and a rejected reply gets one repair;
  - `shortlist score`, which runs the whole path on one live board. It has been run live on OpenAI and Distyl AI postings, for under a cent each.
- **The owner's search preferences (A2)** are answered.
- **Ohio prices (B22):** every unit price in the estimate is the same in us-east-2 as in us-east-1, and AgentCore Identity is available there (`docs/architecture.md` §11).
- **The daily run** (`src/shortlist/intake/`, D37): `run_daily` polls the due boards and queues each new or edited posting; the scoring Lambda screens and scores it. The deployed handlers use `data_api_store`, `bedrock_scoring_model` and `s3_scoring_inputs`.
- **The scoring eval set** (`evals/scoring`): 16 fictional postings. The checks that need no model run in CI; `shortlist eval-scoring` runs the live set by hand. First run on Haiku 5.5, k = 3: pass^3 0.94, pass@1 0.98, $0.03. The score moved up to 15 points between runs (mean 5), and one borderline posting landed on both sides of 60. Recommended, not yet decided by the owner: rescore postings within 15 points of 60 twice more and use the median (`evals/README.md`). `--bedrock-model` runs the set through the deployed profile.
- **Bedrock access (2026-12-16):** the use-case form is on file and the Anthropic agreements for Haiku 5.5, Haiku 4.5 and Sonnet 4.6 are accepted. AWS refused the Haiku 5.5 quota increase on account history; every Claude 5.x quota in the account is 0, in us-east-2 and us-east-1. Haiku 4.5 (5 million tokens a minute) and Sonnet 4.6 (6 million) work. The profile and fact sheet are in the documents bucket.
- **D38 (merged and deployed, 2026-12-16):** the scorer runs on Sonnet 4.6 (`global.anthropic.claude-sonnet-4-6`), with no effort parameter. Eval: pass^3 **1.00**, pass@1 1.00, largest spread 4 points. Haiku 4.5 was rejected: pass^3 0.62.
- **The first live poll (2026-12-16):** run by hand, with no errors. It covered 15 boards and saved and queued 4,093 postings. Then 92 postings were scored, for about $0.94 (about $0.011 a posting, twice D38's estimate), and 2 cleared 60. Scoring was then **paused by hand**: the scoring queue's event source mapping (`551c6546-…`) is disabled, because the rest of the backlog (about $45) could have passed $50. About 4,000 messages wait in the queue, which keeps them for 4 days (until about 2026-12-20 17:40 UTC).
- **D39, proposed (this pull request):** a $50 monthly limit in three lines:
  - code stops scoring at $35 of counted spend, using a `monthly_spend` table and prices per model;
  - the poll stops queueing at the same line;
  - an AWS Budgets action denies Bedrock and queue sends to both intake roles at $45 actual;
  - the budget emails at $40 and when the month is forecast to pass $50.

### Next, in order

1. **Resume scoring under the limit, then turn on the daily run.** Every piece is built and wired (D37, D38). The schedule is off (`intakeScheduleEnabled: false` in `infra/lib/config.ts`).
   - **Owner:** review and merge D39, then approve the deploy. The deploy applies migration 0002 and the Budgets action.
   - After the deploy, turn the scoring trigger back on (`aws lambda update-event-source-mapping --uuid <the mapping> --enabled`). CloudFormation does not re-enable it, because the template never set `Enabled`. The limit then holds the month at $35, so about 3,100 more postings are scored in December and the rest in January.
   - If the queued messages expired first (after about 2026-12-20 17:40 UTC), the unscored postings still carry a `dispatched_hash` and no poll will queue them. Clear it once with `update postings set dispatched_hash = null where fit_score is null and status = 'open'` through the Data API, then run the poll.
   - Subscribe the owner's email to the `shortlist-alerts` topic, which has no subscriber. Since D39 it also carries the Budgets shutoff notice.
   - Then a pull request sets `intakeScheduleEnabled: true`. That meets M2's "done when" in `docs/build-plan.md`.
   - **Owner, later:** file the Haiku 5.5 quota request again; at about a tenth of Sonnet 4.6's price it would score the whole backlog in one month. Switching back is the profile in `infra/lib/config.ts`, `SCORING`, the eval prices and `PROFILE_PRICES` (D38, D39).
2. **Greenhouse job descriptions.** Greenhouse's board list carries no description, so 5 of the 15 boards are stored unscored until the per-job fetch is built.
3. **SerpApi discovery.** It needs an account and a key from the owner, so ask first.

### Files and access a fresh session needs

- **Private, git-ignored files** in `data/private/`:
  - `profile.yaml`: search preferences;
  - `boards.yaml`: the target companies' public boards;
  - `fact_sheet.draft.yaml`: the owner's real fact sheet.

  Read them locally. Never commit them or quote them into public files.
- **AWS:** the CLI uses `AWS_PROFILE=shortlist`. The owner signs in with `aws sso login --profile shortlist`; never ask for credentials.
- **Claude API:** `ant auth status` shows the active sign-in; never ask for a key.
- **Owner-only steps:** the owner approves every deploy and every merge to `main` (§8).
- **Build journal:** the owner keeps one for a portfolio video. After each milestone, offer to add a chapter row.

## 8. Things an agent should ask the owner before doing

- Creating an account or an API key, or the first AWS resources in a new account or environment.
- Spending money (anything beyond free tiers). Building in AWS is approved as the approach (D31); say what a step will cost before it costs anything.
- Changing a rule in §2 or a decision in §3.
- Merging a pull request into `main`. Committing to a branch and pushing it for review is expected. The one standing exception is D34: Dependabot's minor and patch updates to development tools merge on their own once CI passes.
