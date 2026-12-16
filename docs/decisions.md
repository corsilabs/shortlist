# Design decisions

Each entry gives the decision, why it was made, what was rejected, and what it costs. Numbers match the decision log in [architecture.md](architecture.md) §9. Sources are in `reports/` and `research_notes/`.

Status key: **Owner** = decided by the owner in conversation. **Proposed** = proposed by the design work and not objected to. **Verified** = the facts it rests on were checked on 2026-12-09.

---

## Scope and autonomy

### D19. The owner submits every application by hand; no extension in the MVP — Owner, Verified

**Why.** No applicant tracking system (Greenhouse, Lever, Ashby, SmartRecruiters, Workable, iCIMS) lets a candidate submit through an API; all require the employer's private key. Their hosted forms carry reCAPTCHA and fraud scoring. Automating them would mean evading bot detection, which this project will not do. The owner also judged the extension low-value next to the tailored resume and tracker.

**Rejected.**
- *AgentCore Browser filling forms* (v2 design): fragile, against ATS terms, and required a CAPTCHA handoff branch.
- *A custom Chrome extension that fills from the approved manifest*: legitimate, but deferred. It is the natural next feature if submit time becomes the bottleneck.
- *Commercial autofill (Simplify Copilot)*: usable by the owner independently; it cannot load an approved manifest.

**Consequences.** The owner's submit time now counts in the north-star metric (D18). The system needs a "Ready to submit" state and a way to learn that submission happened (D21).

### D12 / D15. Every application needs approval; an unanswered approval expires — Owner

**Why.** AWS's Agentic AI Security Scoping Matrix puts outbound actions on a person's behalf at Scope 2 ("prescribed agency"): a human approves each action. An earlier idea of earned autonomy (auto-approve after a clean track record, or "timeout means proceed") conflicted with that guidance and with the owner's wish to approve everything.

**Rejected.** L1/L2 autonomy tiers. Decision data is still recorded so automation could be argued from evidence later.

**Consequences.** Throughput is bounded by review speed, so the review card's design matters more than model speed.

### D27. The owner picks which postings get a draft — Owner

Owner, 2026-12-09: "it may be nice to have the ability to manually select from a list of jobs that are qualified enough, and at an instant make my resume and add it to the tracker to apply."

**Why.** The earlier design drafted every posting at or above the fit threshold and asked the owner to approve or deny afterwards. That spends a tailoring call, and a review, on jobs the owner would have turned down from the title, company or location alone. Choosing first means a draft exists only for a job the owner wants.

**How.**
- The tracker gets a **Jobs** list: open postings at or above the fit threshold that have no application and have not been passed on. Each row shows the fit score, its rationale, location and close date.
- **Pick** creates the application and starts its workflow execution. The draft takes roughly a minute (one model call, the checks, rendering), then appears under To be approved.
- **Pass** records one of the existing job reasons (wrong level, location, pay, company) on the posting and removes it from the list. Pass reasons tune the fit scorer, as deny-job reasons do.
- The owner can **add a posting by hand** (URL or pasted text). It goes through the same injection screen and scoring before it can be picked.
- Postings below the threshold stay out of the list but remain visible under a filter and can still be picked.

**Rejected.** Drafting every qualifying posting automatically (the v3 design until this change). It may return later as an option above a high score, which is why `applications.started_by` exists; `auto` is reserved and unused.

**Consequences.**
- Picking a job is not approval. The finished draft still needs an approval bound to its manifest hash (D11, D12).
- Screening and scoring now run per posting, before any application exists. The workflow execution starts at the pick, not at discovery.
- "Passed" and "below threshold" are states of a posting, not closed applications. `closed_reason = skipped` is removed.
- "Deny: the job" stays on the approval card for the case where the draft or a changed posting shows the job is wrong.
- Tailoring cost scales with picks instead of with qualifying postings, so the estimate in architecture §10 is now an upper bound.
- Time spent on the Jobs list is owner attention and belongs in the north-star denominator (D18).

### D13 / D14. Structured deny reasons; a denied draft is regenerated once — Owner

**Why.** A free-text "no" teaches the system nothing. Two families of reason do different work: *job* reasons (wrong level, location, pay, company) close the item and tune the fit scorer; *draft* reasons (inaccurate claim, overstated, missing experience, not my voice, wrong answer, other) trigger one automatic revision whose instructions are the reason, the note and any flagged bullets. A second denial closes the item, because repeated retries hide a prompt problem that should be fixed at the source.

**Rule for revisions.** Remove or rewrite, never add claims.

**Consequences.** The revision count must be stored with the application so a retry can never produce a third draft. Every denial becomes an eval case.

### D18. North star: qualified applications per minute of the owner's time — Proposed

**Why.** AWS cost is about $0.15–0.30 per application; the owner's attention is the scarce input. Counting only volume would reward low-quality drafts; the quality floor (all hard checks pass, every claim cited) makes volume conditional.

**Changed in v3.** The denominator now includes submit minutes as well as review minutes. With D27 it also includes minutes spent choosing from the Jobs list.

---

## Orchestration

### D1. Step Functions Standard outside, agentic steps inside — Proposed, Verified

**Why.** The lifecycle has long waits (up to 14 days for approval, open-ended for submission), retries, branches and an audit trail. Those are workflow concerns, and a state machine makes them inspectable. Models are confined to drafting, classifying and extracting. Standard workflows allow executions and task waits of up to one year; Express caps at five minutes.

**Rejected.**
- *A single long-running agent that plans the whole flow*: non-deterministic sequencing, hard to audit, no natural place for a 14-day wait.
- *AgentCore harness via the optimized Step Functions integration*: it is request/response only with a 15-minute cap and suits config-only agents. A custom Runtime agent is called with `arn:aws:states:::aws-sdk:bedrockagentcore:invokeAgentRuntime`.

**Consequences.** One execution per application. The execution ARN is the correlation ID across traces, the manifest and the AgentCore session. The approval wait is a Lambda `.waitForTaskToken` task, not an AgentCore task.

### D11. Approval binds to a hashed manifest — Proposed

**Why.** "Approve" must mean "approve exactly this". The manifest stores the posting snapshot, the resume selection JSON, the cover letter, the answers, the claim-to-fact map and the validation results. Its SHA-256 over canonical JSON is what the owner approves.

**Changed in v3.** With no automated submit, enforcement moved: the tracker API serves the resume files only for an approved manifest whose stored hash matches the files' hash.

**Consequences.** Any revision creates a new manifest. Rendering must be deterministic (D23).

---

## Resume tailoring

### D22. The resume is a structured selection over a fact sheet — Proposed, Verified

**Why.** The risk in LLM-written resumes is fabrication: invented skills, inflated numbers, shifted dates. A July 2026 preprint found that prompt-level grounding alone left 2.5–5.4 hallucinations per resume, and layering deterministic checks cut that to 0.04–0.24 (small synthetic sample; treat as directional). So the model's output space is restricted to things code can verify: fact IDs, their order, a light rephrase of each, skill IDs, and a summary whose every sentence cites fact IDs. The renderer copies all identity facts from the fact sheet.

**Rejected.**
- *Free-form resume generation checked by a grounding model*: the check is probabilistic and the failure is reputational.
- *Prompt-only bans* ("do not add skills"), as in several open-source tailoring tools: not a control.

**Consequences.** The fact sheet is the product's most important input and must be rich: a tailored resume can only be as good as the facts available to select. Each skill declares aliases so the model can mirror a posting's wording ("K8s" vs "Kubernetes") only for skills the owner has.

### D3 / D24. Deterministic checks first, grounding second; one automatic repair — Proposed, Verified

**Why.** Twelve hard checks (schema, fact IDs, exact identity fields, numbers preserved, no new technologies, consistency with earlier approved versions, page count, text extraction, layout lint, no hidden text, render stability) are cheap, exact and explainable. Bedrock Guardrails contextual grounding (Standard tier) then scores rephrased text against the fact sheet as a second opinion. A failing draft gets one repair attempt with the failures as instructions. If it still fails it goes to "Needs you" with Approve disabled, so a fabricated claim can never be approved by a tired click.

**Rejected.** Showing failed drafts in the approval queue with warnings (v2): it puts the burden of catching fabrication on the reviewer.

**Consequences.** A validation repair and a review revision are separate counters, at most one each. Grounding must be called per section because the API limits the checked text to 5,000 characters.

### D25. Resumes are at most one page — Owner

**Why.** The owner has about three years of full-time experience, and one page is the convention at that stage. It also fits the product: tailoring means choosing the few facts that matter for a posting, not listing all of them. The limit was first accepted as 2 pages and changed to 1 on 2026-12-09.

**Consequences.** Hard check 8 fails any draft over one page. The limit stays configurable (`resume.max_pages` in the profile). The drafting prompt must budget for one page, since a draft that is too long costs the single automatic repair.

### D26. Roles at one employer print as one block — Owner

**Why.** The owner wants a bullet from an earlier title at an employer to be usable when it fits a posting better than recent work. Printing it under a later title would date it wrongly. Listing the employer once, with every title and its real dates above one shared bullet list, is the standard way to show promotions: any bullet from the tenure can lead, and nothing is misdated. It also saves lines, which matters at one page (D25).

**How.** Roles whose `employer` is spelled identically in the fact sheet form one block. A selection has one entry per employer and may cite facts from any role there. The block always lists every role at that employer, newest first, even when no bullet comes from one of them, because leaving a title out would make the others appear to cover its years.

**Rejected.** Printing an earlier bullet under the current title and its dates. It claims the work was done in a role and period where it was not.

**Consequences.** A reader cannot tell which title a given bullet belongs to. Hard check 1 rejects a fact from a different employer and an employer selected twice; hard check 2 rejects a missing or altered title or date. Two employers that should not merge must be spelled differently, and one employer must be spelled the same way on every role.

### D28. The base resume is a selection; the report compares by ID — Proposed

**Why.** The review card shows what a tailored resume changes from the owner's base resume. Comparing two rendered texts cannot tell a reworded bullet from a replaced one. Comparing two selections can: a bullet is the same bullet when it cites the same fact, so "added", "removed" and "moved" are exact, and wording is shown separately as a word-level diff of each rephrase against its fact.

**How.** The base resume is a selection file kept beside the fact sheet and checked against it like any other. Employers are matched by name, because a selection may name an employer by any role held there (D26). The keyword report sorts posting terms into covered (the resume text, leaving out the leadership and interests lines, contains the term as the posting spells it), available but unused (the fact sheet has it; the resume does not say it), and gaps. Matching is whole-term and case-insensitive, as a recruiter's search is, and a hyphen and a space count as the same spelling ("proofs of concept" finds "proofs-of-concept"). A one- or two-letter term ("Go", "R") must also match in case, so that "go-live" does not count as Go.

**Rejected.** Diffing the rendered text of two resumes: it reports a moved bullet as one deletion and one insertion and cannot name the fact involved.

**Consequences.** The owner must write and maintain one base selection. A change to the fact sheet version means the base selection is re-checked, since check 1 ties a selection to a version. A gap is reported and never acted on; no code path adds a term because a posting asked for it (rule 2). "Available" searches skills and fact text only, so a term found only in a certification or degree name shows as a gap.

### D34. Dependabot dev-tool updates merge on their own; everything else waits for the owner — Owner, 2026-12-10

**Why.** The owner wants the project to need as little upkeep as possible. Most dependency updates are to development tools (linters, type checkers, the test runner), which never run in AWS or touch personal data; the worst a bad one can do is turn a check red. Reading each of those by hand costs attention for almost no safety.

**How.**
- Dependabot runs monthly, not weekly, and waits 7 days after a release before proposing it (`cooldown`). Most poisoned releases are found and withdrawn within days. Security updates skip the cooldown.
- Development tools are grouped apart from everything else in `.github/dependabot.yml`: `python-dev-tools` and `infra-dev-tools`.
- `.github/workflows/dependabot-auto-merge.yml` turns on auto-merge for a Dependabot pull request only if it is in a dev-tool group, every package in it is on the workflow's allowlist, the update is minor or patch, and no package changed maintainers. Branch protection still requires every check to pass before GitHub merges.
- Everything else waits for the owner: runtime packages (they handle personal data and the API key), `aws-cdk-lib`, `constructs` and the `aws-cdk` CLI (they decide what is deployed), GitHub Actions (they run in CI, and deploys hold AWS credentials), and every major version.

**Rejected.** Auto-merging every passing update: CI catches breakage but not a malicious release, and the proposed `@types/node` 26 update (closed 2026-12-10) passed CI while being wrong for Node 24. Reviewing every update by hand: the owner's attention is the scarce resource (§1 of AGENTS.md). Weekly updates: three times the pull requests for no real gain on a project this size.

**Consequences.** This is a standing approval for one class of merge into `main` (AGENTS.md §8). A merge made by the workflow's token does not start other workflows, so CI does not re-run on `main` after an auto-merged dev-tool update; the same checks already passed on the pull request, against an up-to-date `main`. With strict branch protection, when one Dependabot pull request merges the others fall behind; comment `@dependabot rebase` on them. A mismatch between the groups and the allowlist only ever leaves an update for review.

### D33. Region us-east-2 (Ohio), not us-east-1 — Owner, 2026-12-10

**Why.** The owner already runs other infrastructure in us-east-2, and one region is easier to see and manage. Nothing had been deployed, so the switch costs only a setting and these docs.

**How.** Every stack deploys to us-east-2, and `cdk bootstrap` runs there. Checked against AWS documentation on 2026-12-10, every service the design uses is available in Ohio:
- Claude Sonnet 5.5 and Haiku 5.5: us-east-2 is a source Region for the `us.` profile (served from us-east-1, us-east-2 or us-west-2) and supports `global.`. In-Region inference is not offered, the same as in us-east-1, so nothing the design relied on is lost.
- Bedrock Guardrails Standard tier, through the `us.guardrail.v1:0` profile.
- AgentCore Runtime, Gateway, Policy and Evaluations. Evaluations launched in Ohio at GA.
- SES email receiving (`inbound-smtp.us-east-2.amazonaws.com`).
- Aurora Serverless v2 with the Data API and auto-pause (PostgreSQL 16.3 or later).
- Lambda, Step Functions, EventBridge, S3, KMS, Secrets Manager, Cognito, API Gateway and Amplify.

**Rejected.** Staying in us-east-1: no service the design needs is missing from Ohio. The features the research tied to us-east-1 or us-west-2 are ones the design does not use: the Step Functions AgentCore harness step (rejected in D1), Automated Reasoning checks, and the higher Runtime session quota, which a single user never reaches.

**Consequences.** Two items are still unconfirmed for Ohio (open question B22): AgentCore Identity, which an AWS announcement from 2024 lists in Ohio but no current list was found for; and prices. The cost estimate was priced in us-east-1 and the Ohio figures were not found on AWS's pricing pages. Shortlist should live in its own AWS account, apart from the owner's existing infrastructure in this region. **2026-12-14:** both confirmed. The Price List API gives the same unit prices in us-east-2 as in us-east-1 for everything the estimate uses, and AgentCore Identity's API answers in us-east-2.

### D32. Deploys run on GitHub Actions and reach AWS through OIDC — Owner, 2026-12-10

Replaces CDK Pipelines (the pipeline part of D10, and where D17 said the eval suite runs).

**Why.** CI already runs on GitHub Actions (D31). Running deploys there too keeps every check and every deploy in one place, next to the pull request that caused it, which is easier to follow and to show. CDK Pipelines' main strength, a self-updating pipeline that fans out to many AWS accounts, does not apply to a one-person project. GitHub Actions minutes are free for a public repository.

**How.**
- CDK still defines all infrastructure. Only the thing that runs `cdk deploy` changes.
- A pull request runs CI plus `cdk synth` and `cdk diff`; nothing is deployed.
- A merge to `main` runs a deploy workflow. It asks GitHub for a short-lived signed identity token and exchanges it with AWS STS for temporary credentials (`AssumeRoleWithWebIdentity`). No AWS access key is stored anywhere.
- The deploy role's trust policy accepts only tokens for the `production` GitHub environment of `corsilabs/shortlist` (subject `repo:corsilabs@245055430/shortlist@1491527764:environment:production`), so a fork, an unmerged branch or a job outside that environment cannot deploy. The environment requires the owner's approval and accepts only `main`. The subject uses GitHub's immutable format, which this repository has turned on: each name carries its permanent numeric ID, so a repository deleted and re-created under the same name gets different IDs and cannot deploy. The first deploy failed on 2026-12-14 because the role expected the older, name-only format. Built in `infra/lib/deploy-access-stack.ts`; a test fails if the policy is widened. The role may do only what CDK deploys need: assume the CDK bootstrap roles.
- The eval suite (D17) runs as a job in the same workflow, after the deploy to dev and before the deploy to prod. A failing suite stops the line.

**Rejected.** CDK Pipelines (AWS CodePipeline and CodeBuild): a second place to watch, small extra AWS charges, and its multi-account strength is unused here. A long-lived AWS access key stored as a GitHub secret: the credential most often leaked, and it never expires on its own.

**Consequences.** Done once, with the owner's go-ahead, on 2026-12-10: a member account for Shortlist, `cdk bootstrap` in us-east-2 (D33), and `DeployAccessStack` (A9). Workflows that deploy need `permissions: id-token: write`; CI keeps its read-only token. `.github/workflows/deploy.yml` deploys on a merge to `main` that changes `infra/`, in the `production` GitHub environment, which requires the owner's approval and accepts only `main`. `.github/workflows/infra-diff.yml` shows `cdk diff` on pull requests through a second role, `shortlist-github-diff`, which trusts pull requests from this repository and can only assume CDK's read-only lookup role (AWS's `ReadOnlyAccess`, denied `kms:Decrypt`). So data that must stay unreadable to it is encrypted with a customer-managed KMS key, which the DataStack plan already uses. The CDK bootstrap's CloudFormation execution role has AdministratorAccess (the default); a permissions boundary can narrow it once real stacks show what they need. How dev and prod are separated (two accounts or one) is still to decide.

### D31. Build in AWS from here on, to an enterprise standard, in a public repository — Owner, 2026-12-10

**Why.** The owner: "as a rule going forwards, we can build everything in aws and begin to leverage that architecture. i want to be as thorough as possible as if we were launching an enterprise grade application (even though i know this is overkill), like using CI/CD." The project is a portfolio piece, and the engineering practice is part of what it shows.

**How.**
- The repository is public on GitHub. `main` is protected: changes arrive by pull request, every CI job must pass, history is linear, and nobody force-pushes.
- CI (`.github/workflows/ci.yml`) runs lint, format, strict types and the tests with a 90% coverage floor on Linux, and reviews new dependencies. The tests also run on macOS weekly, outside the required checks (owner, 2026-12-10: macOS runners queued 5 to 15 minutes per pull request, and from M2 the system runs on Linux). Secret scanning with push protection, Dependabot and code scanning are on.
- From M2, features are built on their deployed AWS path (CDK, one stack per concern), not as local-only code first. Deploys go through a pipeline, never the console.
- `CONTRIBUTING.md` holds the working rules; `SECURITY.md` says how to report a problem.

**Rejected.** Keeping the repository private until the walkthrough: the owner asked for public now. Building M2 locally first, as M1 was: superseded by this decision.

**Consequences.** Rule 10 matters more: anything committed is published. The history was scanned for personal data and secrets before the first push and was clean. Continuous delivery does not exist yet; it arrives with the first CDK stack and needs an AWS account, a deploy role that GitHub assumes through OIDC, and the owner's go-ahead on cost. No licence has been chosen, so the code is public to read but not licensed for reuse (open question A8).

### D30. `must_include` marks, enforced by hard check 13 — Owner, 2026-12-09

**Why.** The owner wants some entries on every resume whatever the posting says. In the first live draft from the real fact sheet the model dropped one despite being told to keep it. A prompt instruction is not a control (rule 5), so code enforces it.

**How.** A fact, a skill, a leadership entry or an interest may carry `must_include: true` in the fact sheet. Check 13 fails a draft that leaves a marked skill out of `skills`, a marked interest out of `interest_ids`, a marked leadership entry out of `leadership_ids` or a marked fact out of the bullets; citing a fact in the summary does not count. Marked interests print last on the interests line, placed by code whatever order the model gives. The model sees the mark, and a failure goes to the one repair like any other.

**Consequences.** Each mark takes page space from every resume, so use few. A marked fact also forces its employer or project onto the page. The selection schema's limit on interests rose from six to eight in the same change, so that a marked interest fits beside the owner's usual six.

### D29. M1 calls the Claude API directly, behind an interface — Proposed

**Why.** The local pipeline needs a model before any AWS resource exists. Calling the Claude API needs only a Console sign-in, and the owner's subscription includes API credits. Bedrock bills through AWS (those credits do not apply) and means creating cloud resources a milestone early. The deployed system still uses Bedrock through AgentCore (D2); nothing about that changes.

**How.** The tailoring step depends on a model interface with one method (since D35, `LanguageModel` in the shared `shortlist.llm` package). `ClaudeApiModel` is the only code that imports the SDK; the M3 Bedrock adapter replaces it. One request, no tools, structured output constrained to the selection schema inside an envelope that also carries `posting_keywords` for the report (closing B18). The instructions and fact sheet are cached system blocks; the posting goes last. Model: Sonnet 5.5 (D2). A failing draft gets one repair as a fresh request holding the posting, the failed draft and the failures (D24).

**What the model is not sent.** The owner's name, email, phone, location and links, and each fact's private `evidence` note. Code copies contact details to the resume, so the model has no use for them.

**Refusals.** The request opts into the API's server-side fallback, which retries a request a safety classifier declined on the model the API recommends. The reply records which model answered. Bedrock has no equivalent, so the M3 adapter must handle a refusal itself.

**Consequences.** Tests use a fake model and never call the API or need credentials. Until M2 there is no prompt-injection screen in front of the model (rule 7's screen is a Guardrails filter); the M1 defences are that the posting is passed as data, the model has no tools, and every reply goes through the hard checks.

### D23. Deterministic DOCX and PDF from one JSON — Proposed, partly verified

**Why.** Different ATS parsers favour different formats, so both are produced from the same content. python-docx builds the DOCX from a fixed template; rewriting the zip with fixed timestamps makes it byte-identical across runs (tested). Typst builds a tagged PDF with a fixed creation date, ligatures off and an embedded font. Both fit one Lambda zip of about 40 MB.

**Rejected.**
- *LibreOffice headless* for DOCX→PDF: the Lambda layer is deprecated and the container is large.
- *Headless Chromium* (HTML→PDF): 5–12 s cold starts.
- *LaTeX*: heavy toolchain; RenderCV moved from LaTeX to Typst.

**As built (2026-12-09).**
- Both renderers walk one shared list of layout blocks (`src/shortlist/rendering/layout.py`), so the two files cannot carry different text. The Typst template only styles blocks; it receives canonical JSON through `sys.inputs` and inserts every string as text, never as markup.
- Typst comes from the `typst` PyPI package, pinned to an exact version, because the PDF bytes (and so the approved hash) depend on the compiler version. Upgrading it changes hashes and is a deliberate act.
- The PDF uses Libertinus Serif, which ships inside the compiler, with system fonts ignored. No font file is bundled. The DOCX names Arial, since a DOCX does not embed its font. The two files therefore differ in typeface; bundling one open font for both is an open option.
- The preview thumbnail in python-docx's base template is removed, so the DOCX holds no image.

**Verified.** Both files are byte-identical across runs on macOS arm64 (tested).

**Not yet verified.** That Typst output is byte-identical across platforms. CI must render on the Lambda architecture and compare hashes.

**Consequences.** The two files will not look pixel-identical. Both are checked against the same expected text.

---

## Discovery

### D20. ATS-first discovery; a search API only finds boards — Proposed, Verified

**Why.** Greenhouse, Lever and Ashby publish each company's open roles as unauthenticated JSON, link straight to the employer's form, update within about a minute, and support conditional requests (ETag, 304), so polling is nearly free. Greenhouse also returns every application question, so answers can be drafted in advance. A Google Jobs API (SerpApi free tier, 250 searches a month) is used only to find postings whose apply URL reveals a new company board.

**Rejected.**
- *SearchAPI.io as the main source*: its 100 free searches appear to be one-time; $40 a month after.
- *LinkedIn and Indeed engines*: no individual API; LinkedIn prohibits scraping and has litigated; Google Jobs already aggregates much of both.
- *Workday's CXS endpoint*: unofficial and fragile. Workday postings arrive only through the search API as "manual source".

**Consequences.** A `company_boards` table and a per-ATS poller. Polling etiquette is fixed: every 6 hours with jitter, one request per host at a time, at least 1 second apart, back off on 429. SmartRecruiters' robots.txt disallows bots, so only targeted companies are polled there, once a day.

### D35. Screen, then score; code caps the score — Proposed, 2026-12-14

**What.** Every new or edited posting goes through four steps, in `shortlist.scoring.assess_posting`:
1. A company the owner excluded is dropped by code, before anything is paid for.
2. A posting with no description waits for one (Greenhouse lists carry none).
3. The injection screen checks exactly the text the scorer will read. A blocked posting is marked unsafe and never sent to a model.
4. Haiku 5.5 extracts the requirements and knockout questions and proposes a score from 0 to 100. Code then applies three rules that can only lower it.

**Why.** Rule 7 says outside text is screened before a model reads it. Screening the exact message, not the raw posting, means nothing the model sees went unchecked. A model score is a judgement, so the parts of it that are facts about the owner's own preferences are enforced in code, the same way fact IDs are (rule 5):
- *Deal breakers and must-haves.* The model copies entries from the profile's `deal_breakers` and `must_have` lists. An entry that is not in the profile word for word rejects the reply, because the model invented it. Any real hit keeps the score below the threshold.
- *Pay.* If the posting states a top of range below `minimum_base_usd`, the score stays below the threshold.

Each lowered score records why, so the tracker can show it.

**How.**
- *The screen* is an interface, `PromptScreen`. `GuardrailsScreen` calls `ApplyGuardrail` with `source="INPUT"`, which evaluates all of the content as user input. Long text is checked in 5,000-character pieces that overlap by 500, so a short attack split across a boundary is still seen whole. The screen fails closed: an error or an unknown answer is no verdict, and no verdict means no model call.
- *The model boundary* moved from `shortlist.tailoring` to a shared `shortlist.llm` package (`LanguageModel`, `ModelRequest`, `ClaudeApiModel`), with one `ModelSettings` per step: Sonnet 5.5 at high effort for tailoring, Haiku 5.5 at medium effort for scoring. The server-side refusal fallback stays on for Sonnet; Haiku has no fallback, so its requests do not ask for one.
- *What the scorer sees.* The owner's search preferences (without excluded companies or saved queries), the minimum base pay, and a summary of their experience: roles, dates, fact text, skills, education and certifications. It does not see the name, contact details, `evidence` notes or any attestation; the profile loader reads only `search`, `compensation.minimum_base_usd` and `fit.auto_skip_below`.
- *The reply* is generated from a pydantic model, so the schema and the check cannot drift. Every field is required. Model text is cleaned to printable, single-spaced characters and bounded; a reply over a bound is rejected, not trimmed.
- An architecture test keeps `llm` and `screening` free of every other project package, and keeps `scoring` out of tailoring, rendering, validation and the report.

**Rejected.**
- *A local keyword or regex screen.* Easy to evade and easy to trip on ordinary postings ("ignore" and "instructions" appear in real job ads). The managed filter is the control; the posting-as-data prompt and the absence of tools are the backstops.
- *Trusting the model's score as given.* A posting that told the model to rate it highly, or a model that misread a deal breaker, would reach the Jobs list.
- *Repairing a bad scoring reply.* Scoring is cheap and nothing depends on one reply; a failed posting stays unscored and is tried on the next run.

**Years of experience are counted by code.** The first live run (2026-12-14, three OpenAI postings) showed Haiku putting four years of roles at "about three". Under rule 4 a number like that is a fact, so `shortlist.fact_sheet.experience` counts it from the role dates (each month once, so a side business held alongside a job is not added twice) and the context gives it as `professional_experience`. The same run passed all three postings through the guardrail with no false positive, so strength stays HIGH.

**One repair for a rejected reply.** On the owner's first run with real preferences (2026-12-14), Haiku listed a posting's own requirement (French) as one of the owner's missing must-haves, though the owner has none. Code rejected it, as designed, and the posting went unscored. Two changes: the instructions now say these lists come only from the preferences and stay empty when the preferences are; and a rejected reply gets one repair, as a resume draft does (D24), with the reply and the problem quoted back. A second rejection is final, and a service failure is not repaired. The same posting then scored on the first try.

**On Bedrock (2026-12-14).** `shortlist.llm.bedrock.BedrockModel` calls `bedrock-runtime` `InvokeModel` with the same request body `ClaudeApiModel` sends (`request_params`), less the model name and plus `anthropic_version`. So the instructions, the cache breakpoint after the context, the effort and the JSON Schema output format are identical on both, and the eval set measured on the Claude API holds for the deployed scorer. Converse was rejected: it has its own message shape, so caching, effort and the output format would need translating, a second place for the two paths to drift. Throttling and 5xx answers are retried in code, three attempts with 1 s then 2 s waits, with the AWS SDK's own retries off so they do not multiply; anything else is a `ModelError` naming the AWS error code only, because Bedrock's error text can quote the request. Settings that ask for the server-side refusal fallback are refused, since Bedrock does not offer it (scoring never asks; tailoring will decide in M3). The scorer uses the `global.` Haiku 5.5 profile: `us.` costs 10% more (`docs/architecture.md` §11), and the owner set no data-residency rule (D33 chose a Region, not a residency boundary). What leaves the US is the scoring context (search preferences and the experience summary, no name or contact details) and the posting. At about $1 a month of scoring the 10% is about 10 cents, so if the owner wants processing kept in the US, set `SCORING_MODEL_ID` to `us.anthropic.claude-haiku-5-5`; no code changes. `ModelReply` now also counts cache writes (`cache_write_input_tokens`), which both services bill above the input rate.

**Where the guardrail lives.** In its own `GuardrailStack`, not the planned `AgentStack`: scoring needs it in M2, before any agent exists, and email triage will use the same one. One filter: prompt attack on input, Standard tier, strength HIGH, block. Callers use a published version, never DRAFT; the version's description carries a hash of the configuration, so a change publishes a new version. Strength is set in `infra/lib/config.ts` and is calibrated on live postings: lower it only with evidence of false positives, recorded here.

**Consequences.** The guardrail has no standing cost; each check is billed per 1,000 characters. `shortlist score` runs the whole path on one live board for a demo or a calibration run. How a posting reaches `assess_posting` in AWS is still B16. The 5,000-character piece size rests on an input limit not found in AWS's documentation (B23).

### D37. Postings reach the scorer through an SQS queue — Proposed, 2026-12-14

**What.** Resolves B16. The scheduled run is split in two Lambdas joined by a standard SQS queue:
- *Poll* (EventBridge Scheduler, every 6 hours with a 30-minute flexible window): polls each due board, saves what changed, and sends one message per new or edited posting. It calls no model and has no Bedrock permission.
- *Score* (the queue's consumer, batch size 1, at most 2 at once): screens and scores one posting and writes the result. A failure goes back to the queue; after the third attempt the message moves to a dead-letter queue, and an alarm fires.

**Why, in numbers.** Model and guardrail costs are the same whichever trigger is chosen, so the choice turns on time and retries. Latency per posting is assumed at about 5 seconds (one guardrail call per 5,000 characters, one Haiku call, two on a repair); measure it on the first run.

| | Inline in the poll Lambda | SQS → scoring Lambda (chosen) | Express workflow per posting |
|---|---|---|---|
| Steady state (about 1,300 postings a month, §10: about 11 per 6-hour run) | About 1 minute a run: fits | Fits | Fits |
| First poll of about 15 boards (the three checked live listed 718, 309 and 907; say 5,000 postings) | 15-minute cap: about 160 a run, so about 8 days | About 3.5 hours at 2 at once | Similar to SQS, with a concurrency cap still needed |
| A failure | Tried again at the next run, 6 hours later, with no attempt limit | Tried again within minutes, 3 attempts, then a dead-letter queue | Retries per state; no dead-letter queue of its own |
| One slow posting or board | Delays every board after it | Isolated | Isolated |
| Extra cost | None | Inside the free tiers (SQS and Lambda: 1 million requests a month; Lambda 400,000 GB-s, against about 3,300 GB-s here) | Pennies, plus a state machine to own |

Scoring a 5,000-posting first poll costs about $6 once at the §10 central prices (about $0.0012 a posting for scoring and screening together); the steady state stays about $1.60 a month.

**How.**
- `shortlist.intake.run_daily` hands each posting to a `Dispatcher`. `QueueDispatcher` sends it; `InlineDispatcher` screens and scores it. The scoring Lambda runs `InlineDispatcher` for each message (`handle_scoring_records`), so screening and scoring have one code path, and going back to inline is one argument.
- A posting is *pending* while its `content_hash` differs from its `dispatched_hash`, the hash last handed on. The run saves a poll first, in one transaction, and dispatches after, so a run that dies in between loses nothing: a board with a pending posting is fetched without its ETag next time, because a 304 has no text to score.
- The consumer skips a message whose posting has changed or gone since it was sent; a newer message carries the new content. Delivery is at least once, so a posting can be scored twice: a fraction of a cent, and the same row.
- A posting over the scorer's 60,000-character limit is recorded without a call, so it is not fetched and refused every run.
- Each board is due when its `poll_interval` has passed, give or take an hour, and its `next_poll_after` (back-off or `Retry-After`) has passed. Boards never polled go first, then the oldest. The run stops starting work with 60 seconds left; what is left is pending for the next run.
- Queue settings: scoring timeout 180 seconds, visibility timeout 1,080 seconds (six times the timeout; both raised from 120 and 720 on 2026-12-14, see the IntakeStack note below), `ReportBatchItemFailures` on, maximum concurrency 2 on the event source mapping, `maxReceiveCount` 3, dead-letter retention 14 days.

**Rejected.**
- *Inline in the poll Lambda.* Simple, and it fits the steady state, but a first poll or a board that edits every posting at once takes days, a failure waits 6 hours, and a posting that always fails is retried forever.
- *An Express workflow per posting.* Step Functions earns its place where there are waits and branches (D1). Screening then scoring is two calls in one function; a state machine would add a resource and a start call per posting without a capability the queue lacks.

**Consequences.**
- Three columns beyond the first data model: `company_boards.failures` and `next_poll_after`, so back-off and `Retry-After` outlive a run, and `postings.dispatched_hash`. `postings.requirements` also holds the scorer's knockout questions and the reasons code lowered a score.
- The Data API store, the Bedrock scoring model and loading the profile and fact sheet from S3 are factories in `shortlist.intake.handler`; the deployed handlers refuse to run until they exist.
- Greenhouse lists carry no description, so its postings are stored as "no description" until the per-job fetch is built.
- Maximum concurrency 2 is a guess at a safe Bedrock rate for a new account; check the Haiku 5.5 quotas in us-east-2 before raising it.

**IntakeStack, 2026-12-14.** `shortlist-intake` (`infra/lib/intake-stack.ts`) deploys the design above. What the build settled:
- *Calling a `global.` profile.* `SCORING_MODEL_ID` is `global.anthropic.claude-haiku-5-5` (ACTIVE in us-east-2). AWS's documented policy for global cross-Region inference has three parts, and the scoring role has exactly those: `bedrock:InvokeModel` on the profile in us-east-2; on the us-east-2 foundation model, only when `bedrock:InferenceProfileArn` is that profile; and on the Region-less `arn:aws:bedrock:::foundation-model/anthropic.claude-haiku-5-5`, only through that profile and with `aws:RequestedRegion` `unspecified` (Bedrock evaluates the global model with that value). A wildcard Region on the model ARN is not needed and was left out. The model cannot be called directly or through another profile.
- *Calling the Standard-tier guardrail.* `bedrock:ApplyGuardrail` needs the guardrail and the `us.guardrail.v1:0` profile in each Region it routes to from Ohio: us-east-1, us-east-2 and us-west-2.
- *No reserved concurrency on the poll.* The account's Lambda concurrency limit is 10, and Lambda keeps at least 10 unreserved, so any reservation fails the deploy. Runs cannot overlap anyway: Scheduler starts them at least 5.5 hours apart, each stops within 15 minutes, and Lambda's own retries of the asynchronous call are off (a failed run waits for the next one and raises the error alarm). Ask AWS to raise the limit before adding a reservation.
- *The Lambda bundle.* Both Lambdas run one asset: the `shortlist` package, the JSON Schemas, and four packages (`boto3`, `jsonschema`, `pydantic`, `pyyaml`) installed from a lock with hashes (`infra/lambda/requirements.txt`) as arm64 Python 3.12 wheels, so every synth bundles the same bytes. Not the whole of `pyproject.toml`: Typst, python-docx, pypdf and the Anthropic SDK would add about 110 MB the intake path never imports. A test reads the handlers' imports and fails if one needs a package the lock lacks. pip runs on the host when Python 3.12 is there, else in Docker; CI, the diff and the deploy set up Python 3.12, and a change to `src/shortlist/` or `schemas/` now triggers the diff and the deploy.
- *Queues and alarms.* Both queues use SQS-managed encryption (the messages are public postings) and refuse requests without TLS. The two alarms (any dead letter, any failed poll) notify a new `shortlist-alerts` SNS topic with no subscriber yet; DeployAccessStack has no topic, since its budget emails directly.
- *Scoring timeout 180 s, not 120.* The Data API store waits up to 55 s for a paused database to resume. Add up to 13 guardrail pieces (about 15 s) and two Haiku calls with the SDK's retries (about 60 s), and the worst case is about 130 s, over the first estimate. The visibility timeout stays six times the timeout: 1,080 s. A typical posting still takes about 5 s, so cost does not change.
- *Off until wired.* The schedule ships disabled (`intakeScheduleEnabled` in `infra/lib/config.ts`) and is switched on in the pull request that wires the adapters.
- *Before the first scored posting.* The account's applied quotas for Haiku 5.5 are 0 tokens a minute, through both `global.` and `us.` (the AWS default is 10 million), and Anthropic model access is not yet enabled. Both are the owner's steps.

---

### D38. Score with Sonnet 4.6 until AWS opens the Claude 5.x models to this account — Proposed, 2026-12-16

**What.** The scorer calls Claude Sonnet 4.6 through `global.anthropic.claude-sonnet-4-6` instead of Haiku 5.5. It is sent no effort and no thinking, as it was measured; `ModelSettings.effort` became optional for this, since Haiku 4.5 rejects the parameter. Everything else in D35 stands: the screen, the copied-entry check, the one repair and the three code caps. `shortlist eval-scoring --bedrock-model` runs the eval set through the deployed profile, so the measured model is the one the Lambda calls. This moves scoring up a tier from D2 (Haiku for scoring) for as long as the 5.x models are closed.

**Why.** AWS will not let this account call the Claude 5.x models yet:
- The applied Haiku 5.5 quota is 0 tokens a minute through both `global.` and `us.`, in us-east-2 and us-east-1. The increase to 10 million was refused on 2026-12-16 ("model access for a given account may depend on factors such as ... account history"; it "is subject to change automatically as time passes"). Every Claude 5.x quota in the account is 0.
- With the use-case form on file and the Marketplace agreement accepted, `InvokeModel` still returns `AccessDeniedException: ... not available for this account`. A call that fails this way is not billed.
- The Claude 4.x models have default quotas in us-east-2 through `global.`: Haiku 4.5 5 million tokens a minute, Sonnet 4.6 6 million. Both agreements were accepted on 2026-12-16, and both models answer.

**Measured** (k = 3, 16 cases, guardrail version 1, `evals/README.md`):

| | Haiku 5.5 (2026-12-14) | Haiku 4.5 | **Sonnet 4.6** |
|---|---|---|---|
| pass^3 | 0.94 | 0.62 | **1.00** |
| pass@1 | 0.98 | 0.69 | **1.00** |
| Largest / mean spread | 15 / 5.0 | 10 / 3.4 | **4 / 0.6** |
| Repairs | 0 | 2 | 0 |
| Cost of the run | $0.03 | $0.16 | about $0.23 |

Haiku 4.5 failed in two ways. In 12 runs on 5 cases, it reported the owner's must-have `customer-facing` as missing from postings with customer or client work in them (a principal role that meets "our most senior customer executives", a solutions architect role leading "architecture sessions with customer stakeholders"). Code then keeps the score below 60, so on `borderline-solutions-architect-gcp` it turned a 72 into 59 twice and would have hidden the posting. It also scored the posting that requires fluent French 72, above the case's 20-65. Sonnet 4.6 flagged `customer-facing` only on the iOS and research-scientist postings, which lack it; scored the GCP architect 62 and the French posting 62 on every run; and never moved a score by more than 4 points.

**Cost.** Sonnet 4.6 is $3.00 / $15.00 per million input / output tokens through `global.` ($0.30 for a cache read, $3.75 for a cache write). Unlike Haiku 4.5, whose minimum cacheable prompt is longer than the ~2,100-token shared context, Sonnet 4.6 caches it: every eval call read it from the cache. A posting costs about $0.0053 for the model and $0.0002 for the screen, against $0.0012 planned on Haiku 5.5 and $0.0038 on Haiku 4.5. The first 5,000-posting backlog costs about $28 instead of $6; the steady state, about $8 a month instead of $1.60 (about $1 of it is one cache write per 6-hourly run).

**Rejected.**
- *Haiku 4.5.* A third cheaper, but pass^3 0.62, and its must-have mistake hides postings the owner wants.
- *Waiting for Haiku 5.5.* Costs nothing, but M2 stalls for an unknown time.
- *Calling Bedrock from us-east-1.* The applied quota there is 0 too; the 10 million once noted in §11 was AWS's default, not this account's value.
- *The Claude API until AWS opens up.* Keeps Haiku 5.5, but needs an Anthropic key in Secrets Manager, the SDK in the Lambda bundle and a second deployed provider.
- *An open-weight model already callable (GPT-OSS-120B, Qwen3, Mistral Large 3).* Cheaper, but drops D2's Claude choice, needs a second adapter (different request format, no prompt caching) and scores lower on public benchmarks.
- *GPT-6 Luna.* Haiku 5.5's price, but it goes through the same Marketplace review that refused Claude.

**Consequences.**
- The rescoring band recommended in `evals/README.md` (rescore postings near 60 and take the median) was sized for Haiku 5.5's 15-point spread. At Sonnet 4.6's 4 points it may not be needed; re-measure with `--runs 5` before deciding.
- The Haiku 5.5 quota request is filed again later. Going back is one line in `infra/lib/config.ts`, `SCORING` back to Haiku 5.5 at `effort="medium"`, the eval prices, and an eval run.
- M3 tailoring calls for Sonnet 5.5, whose quota is 0 too. Sonnet 4.6 is the likely stand-in there, decided by the tailoring evals.
- The scoring Lambda's IAM policy follows `scoringModelId`, so it now allows Sonnet 4.6 only.
- **Measured live, 2026-12-16 (D39):** the first 92 real postings cost about $0.010 each for the model, twice the eval's figure: real postings are longer and the replies run about 400 output tokens. The backlog of 4,093 postings would cost about $45, not $28.

### D39. A $50 monthly limit: a spend count in code, then an automatic shutoff — Proposed, 2026-12-16

**What.** The owner asked for "a hard limit of 50 dollars usage per month. i dont want to go over that at all". AWS has no setting that stops a bill at a figure, so the limit is built in three lines, each one below the next:

| Line | Where | What happens |
|---|---|---|
| $35 of screening and scoring in the month (UTC) | Code, `src/shortlist/intake/spend.py` | Before each posting, the scoring Lambda reads the month's total from `monthly_spend`. If the posting might not fit (a $0.25 reserve, the worst case of one posting), it is not screened or scored: its `dispatched_hash` is cleared, so it stays pending, and the message is deleted. After each posting, the cost of its calls, priced from the reply's token counts, is added in one statement. The poll reads the total once per run and queues nothing once it is spent. |
| $45 of actual spend in the account | AWS Budgets action on `shortlist-monthly`, in `IntakeStack` | Budgets attaches `shortlist-spend-stop` to both intake roles: an explicit deny on every Bedrock call, every screen and every queue send. It notifies `shortlist-alerts`. It stays attached until reversed by hand in the Budgets console. |
| $50 | The existing budget | Emails at 80% of actual spend and when the month is forecast to pass 100%. |

Both Lambdas refuse to start without `MONTHLY_SPEND_LIMIT_USD`, and the scorer refuses a model it has no price for: a missing limit stops the work rather than lifting the limit. `IntakeStack` refuses limits out of order (0 < $35 < $45 < $50).

**Why this shape.**
- Only the code line acts at once. AWS bills Bedrock hours after the calls, so a budget reads spend late; at the measured rate (two scoring Lambdas, about $0.011 a posting) a lag of several hours could pass $50 before Budgets acts. The code counts the same tokens Bedrock bills, before the next call.
- The Budgets action backs up the code. A bug in the count, a price that drifts or a cost outside scoring would otherwise go unchecked until the bill.
- $15 is left between the code limit and $50: the rest of the account (about $3 a month: Aurora, KMS, Secrets Manager) and spend not yet billed. The ledger also misses the ~$1 the first live run spent before it existed.
- Deferred postings are not lost and not failed: they stay pending, are not sent to the dead-letter queue, and the first poll of the next month queues them.

**Rejected.**
- *A budget alert alone.* It already existed; it emails and stops nothing.
- *A Budgets action alone.* Hours late, for the reason above.
- *Cutting Bedrock with a service control policy.* An SCP is attached from the organization's management account, which the pipeline does not deploy to; the IAM deny does the same for the two roles that spend.
- *Counting with CloudWatch's Bedrock token metrics.* Minutes late and account-wide; the reply's own counts are exact and per posting.
- *A cheaper model to fit the backlog under $50.* Haiku 4.5 failed the evals (D38). The limit spreads the backlog over two months instead.

**Consequences.**
- The 4,093-posting backlog takes about two months: about 3,100 postings in December, the rest in January, then about 1,300 new postings a month (about $14).
- **M3 must join the same count.** Tailoring at §10's central estimate adds about $17 a month; with scoring at its measured cost the central total is about $44, and the high case passes $50. Tailoring's calls have to add to `monthly_spend` and check it too, and the split between scoring and tailoring is the owner's to choose.
- A shutoff that fires needs a person: reverse the action in the Budgets console once the cause is understood.
- Prices are in code (`PROFILE_PRICES`). A new model needs its price there first, or the scorer will not start.

## Email and calendar

### D7. Mail arrives by a Gmail forwarding filter to SES — Proposed, Verified

**Why.** The app then holds no credential that can read the mailbox. There is no watch to renew and no dependence on password changes. SES receiving costs about $0.10 per 1,000 emails.

**Note.** The original reason (Gmail read scopes are "restricted" and need a security assessment) no longer applies: an Internal Workspace app is exempt. The decision stands on least privilege and fewer moving parts.

**Rejected, for now.** Gmail API with `users.watch` and Pub/Sub. Revisit only if backfill, reply context, or mail that Gmail files as spam becomes necessary.

**Consequences.** The filter must include ATS no-reply senders so confirmation emails arrive. Use the SES S3 action (40 MB limit), not SNS (150 KB).

### D21. Submission is confirmed by a click or a matched email — Proposed

**Why.** With manual submission the system cannot observe the submit. "I submitted" is the fast path; an "application received" email, matched by company, role and time window, closes the card even if the owner forgets to click.

**Consequences.** A new email class, `application_received`, and a matching rule that must prefer no match over a wrong match.

### D5 / D16. Google access through AgentCore Identity, Calendar only — Proposed, Verified

**Why.** `calendar.app.created` lets the app create its own secondary calendar and manage events only there, so Google itself enforces "dedicated calendar". A Cedar policy on the Gateway adds: no attendees (so no invitation is ever sent to anyone), and only from a classified, screened email. Only confirmed times are written; proposals go to "Needs you".

**Configuration that is easy to miss.** Consent screen user type Internal; `customParameters` `access_type=offline` and `prompt=consent`; one standalone workload identity with a fixed user ID; a small HTTPS callback for the one-time consent; on `invalid_grant`, raise a card and re-consent with `forceAuthentication=true`; never request `cloud-platform`.

---

## Platform

### D2. Tiered Claude models — Proposed, Verified

Haiku 5.5 for scoring and email classification; Sonnet 5.5 for tailoring; Opus 5.5 only if evals show a quality gain worth roughly double the drafting cost. `global.` inference profiles are about 9% cheaper than `us.`. Prompt caching of the fact sheet and instructions cuts tailoring input cost by about two-thirds. Batch inference is not available for 5.5 models.

### D6. Aurora Serverless v2 PostgreSQL with pgvector, auto-pause — Proposed, Verified

**Why.** Relational data (applications, decisions, boards) plus small embeddings in one place, and it is the service an enterprise customer would most likely already run. Minimum capacity 0 ACU makes it about $2–15 a month idle; resume takes about 15 seconds.

**Rejected.** Aurora DSQL (about $0 but no vector type) and DynamoDB (pennies, no vector index). Either is a reasonable swap if cost or cold start matters more than the portfolio story.

**Consequences.** No RDS Proxy and no long-lived connections, both of which prevent pausing. Use the Data API. Schedule with EventBridge, not `pg_cron`.

### D36. DataStack: the schema is versioned SQL, applied by a custom resource through the Data API — Proposed, 2026-12-14

**What.** `shortlist-data` (`infra/lib/data-stack.ts`) holds the database, the documents bucket and the key that encrypts both. The schema is numbered SQL files in `src/shortlist/migrations/sql/`, applied on deploy by a CloudFormation custom resource: a small Python Lambda that calls the Data API.

**Why.**
- *Repeatable and reviewed.* A migration is a file in a pull request, and it reaches the database only through the same approved deploy as the infrastructure. Nothing is run by hand against the database.
- *No new access.* The deploy role may only assume the CDK bootstrap roles (D32), so a migration step in the workflow would need it widened. The custom resource runs inside CloudFormation with its own role, which may use the Data API on this one cluster and read its secret, nothing else.
- *Fails safe.* A failing migration fails the custom resource, and CloudFormation rolls the deploy back. Each migration runs in one transaction, so it lands whole or not at all.

**How.**
- *Migrations.* `NNNN_name.sql`, numbered from 0001 with no gaps. `schema_migrations` records each applied version with a SHA-256 checksum. An applied migration that was later edited stops the run: a change is a new migration. Migrations are forward-only and additive, because a CloudFormation rollback runs the older code against the newer schema; the runner reports versions it does not know rather than failing on them. The resource's properties carry a hash of the files, so only a deploy that changes them runs the Lambda. Delete does nothing: the tables are never dropped from here.
- *The Lambda* ships only `shortlist.migrations` (an architecture test keeps that package free of the rest of the project, and an infra test pins what the zip holds). Python 3.12, arm64, no VPC. It waits out a paused database (`DatabaseResumingException`) for up to two minutes.
- *Database.* Aurora PostgreSQL 16.13 (D33 checked 16.3 or later), one `db.serverless` writer, 0 to 2 ACU with a 5-minute auto-pause, Aurora Standard storage, Data API on, no RDS Proxy (D6). Its own VPC with two isolated subnets: no internet gateway, no NAT gateway, no inbound rule, flow logs on. RDS generates the master password and keeps and rotates it in Secrets Manager, so no rotation Lambda is needed. Deletion protection on, 7-day backups, kept as a snapshot if the stack is deleted. PostgreSQL logs go to CloudWatch for a year.
- *Documents bucket.* One bucket, versioned (manifests record the fact sheet's version ID), SSE-KMS with an S3 bucket key, public access blocked, TLS 1.2 required, access logs to a separate log bucket that also takes the VPC flow logs. Kept if the stack is deleted. Raw email stays with EmailStack.
- *Key.* A customer-managed KMS key, rotated yearly, kept if the stack is deleted. Its policy denies the read-only diff role and CDK's lookup role every cryptographic action (D32), and a test pins that statement.
- *No embedding column yet.* The model and dimension are open (B11), so pgvector is not enabled and `postings.embedding` is left out; a later migration adds both.

**Rejected.**
- *A migration step in the deploy workflow:* needs the deploy role widened, and runs outside CloudFormation's rollback.
- *A migration tool such as Flyway or Alembic:* it needs a database connection, so a network path, a NAT gateway or VPC endpoints, and a bigger Lambda, for two tables.
- *CDK's `AwsCustomResource` calling the Data API directly:* one statement per resource and no record of what ran.
- *A secret created by CDK with a rotation Lambda:* the Lambda would need a network path to the database and to Secrets Manager. The RDS-managed secret rotates without one.

**Consequences.** About $1.50 a month while the database sleeps (the key and the secret) and $3–6 with a daily run. The migration Lambda signs in as the master user; services that come later should get their own database roles through a migration. The first deploy creates the account's first database, so it waits for the owner's merge and approval (AGENTS.md §8).

### D8. Retrieval only aids selection — Proposed

The fact sheet is the source of truth. pgvector retrieval may shortlist relevant facts for the drafting agent, but it never decides whether a claim is grounded.

### D9 / D10. Amplify and Cognito for the tracker; CDK for everything — Proposed

Standard, low-effort choices that keep the whole system in one cloud and one IaC tool. The deploy pipeline is GitHub Actions with OIDC, not CDK Pipelines (D32).

### D17. An eval suite gates deploys — Proposed

20–50 tasks seeded from real denials. Code evaluators for the hard checks, trajectory evaluators for step order, LLM judges for relevance and voice. Report pass^k rather than single-run pass rates. Runs as a job in the GitHub Actions deploy workflow, between dev and prod (D32); a failing suite blocks the deploy.

### D4. AgentCore Browser — Removed

See D19.
