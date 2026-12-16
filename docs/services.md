# Services

What each service does in this system, how to configure it, and what goes wrong. The system deploys to us-east-2 (D33). Prices were checked in us-east-1 on 2026-12-09 and are the same in us-east-2 (Price List API, 2026-12-14, B22); re-check before relying on them. Raw notes with URLs: `research_notes/Unverified items check/`.

## AWS

### Step Functions (Standard)
- **Role.** One execution per application. Owns sequence, retries, branches and both human waits.
- **Config.** Standard workflow (Express caps at 5 minutes). Human waits are Lambda tasks with `.waitForTaskToken` and `TimeoutSeconds` (14 days = 1,209,600). The tracker API stores the task token server-side and calls `SendTaskSuccess` with a decision payload.
- **Agent call.** `arn:aws:states:::aws-sdk:bedrockagentcore:invokeAgentRuntime`. IAM for SDK integrations is not generated for you.
- **Gotchas.** Make `SendTaskSuccess` idempotent per manifest. Never put the approval wait on the agent task.
- **Cost.** About $0.25 a month at this volume.

### EventBridge Scheduler
- **Role.** Triggers the daily discovery run and the 6-hourly board polls: `rate(6 hours)` with a 30-minute flexible window for jitter. Each board's `poll_interval` decides whether a run polls it (D37).
- **Config.** The intake schedule `shortlist-intake-poll` invokes the poll Lambda through its own role, which trusts Scheduler only for this account's `default` schedule group; retry policy 3 attempts within an hour (delivery failures only). It is on since 2026-12-16 (`intakeScheduleEnabled`); turning it off stops new polls, not the scoring of postings already queued.
- **Gotcha.** Use it instead of `pg_cron`, which does not run while Aurora is paused. Scheduler invokes Lambda asynchronously, so Lambda's own retries apply unless turned off; the poll has them off. The execution role's `aws:SourceArn` condition must name the schedule group (`…:schedule-group/default`), never one schedule: a schedule's own ARN fails the create with "must allow AWS EventBridge Scheduler to assume the role" (first `shortlist-intake` deploy, 2026-12-14).

### SQS (scoring queue)
- **Role.** Carries each new or edited posting from the poll Lambda to the scoring Lambda (D37).
- **Config.** Standard queue, SQS-managed SSE, TLS required. Scoring Lambda: batch size 1, `ReportBatchItemFailures`, maximum concurrency 2 on the event source mapping, timeout 180 s (the store waits up to 55 s for a paused database). Visibility timeout 1,080 s (six times the function timeout). `maxReceiveCount` 3 to a dead-letter queue kept 14 days, with an alarm on any message in it. Alarms notify the `shortlist-alerts` SNS topic.
- **Gotchas.** Delivery is at least once: the consumer skips a message whose posting has changed since. The code caps a message at 256 KB, the long-standing SQS limit; any posting the scorer accepts fits. Cap the rate with the event source's maximum concurrency, not reserved concurrency: with reserved concurrency Lambda throttles the queue's pollers, which uses up receive attempts and can send good messages to the dead-letter queue.

### Lambda
- **Role.** Resolver, pollers, scoring, validators, renderer, email triage, tracker API handlers, task-token holders.
- **Config.** Python 3.12, arm64. The renderer ships python-docx and the Typst Python package (about 40 MB zipped) plus one bundled font.
- **Gotcha.** Open and close database access per call (Data API); a warm connection pool keeps Aurora awake.
- **Intake bundle.** The poll and scoring Lambdas ship `shortlist`, the schemas and a hash-pinned lock (`infra/lambda/requirements.txt`, regenerated with `uv pip compile`). A package a handler newly imports goes in `infra/lambda/requirements.in`; a test fails until it does.
- **Gotcha.** The account's concurrency limit is 10, and Lambda keeps 10 unreserved, so reserved concurrency fails the deploy until AWS raises the limit.

### Amazon Bedrock (Claude)
- **Role.** Haiku 5.5: requirement extraction, fit scoring, email classification. Sonnet 5.5: tailoring. Opus 5.5: only if evals justify it.
- **Config.** Use inference profiles: `global.anthropic.claude-haiku-5-5` and `global.anthropic.claude-sonnet-5-5` (the `us.` twins exist too; B5). 5.5 models have no in-Region option in us-east-1 or us-east-2. Use the `bedrock-runtime` endpoint, `InvokeModel` with the Claude Messages body and `anthropic_version: bedrock-2023-05-31` (`shortlist.llm.bedrock`). The scoring Lambda reads the profile ID from `SCORING_MODEL_ID`.
- **IAM for a `global.` profile.** Three statements, as AWS's "Global cross-Region inference" page gives them and `IntakeStack` pins in a test: `bedrock:InvokeModel` on the inference profile ARN in us-east-2; on `arn:aws:bedrock:us-east-2::foundation-model/anthropic.claude-haiku-5-5` only through that profile; and on the Region-less `arn:aws:bedrock:::foundation-model/anthropic.claude-haiku-5-5` only through that profile, with `aws:RequestedRegion` = `unspecified` (`docs/architecture.md` §11).
- **Model access.** Anthropic models need a one-time use-case form per account, and AWS says the first call to a Marketplace model starts its subscription (re-check before relying on it). Neither was done in the Shortlist account as of 2026-12-14 (B5). The account's applied Haiku 5.5 tokens-per-minute quota was also 0 in us-east-2 for both profiles; it needs a Service Quotas increase.
- **Prompt caching.** Cache the fact sheet and instructions (1-hour TTL). Minimum 512 tokens per checkpoint, at most 4.
- **Gotchas.** No batch inference on 5.5 models. Haiku 5.5 prompts over 100k tokens cost 5× more, so never send a whole board in one prompt.
- **Price (global, per million tokens in/out).** Haiku 5.5 $0.10/$0.50; Sonnet 5.5 $2.00/$10.00; Opus 5.5 $4.00/$20.00. Cache reads cost 5% of input.

### Bedrock AgentCore Runtime
- **Role.** Hosts the tailoring agent behind a versioned endpoint, so a prompt or model change is a new version that evals can gate.
- **Config.** Session ID = the Step Functions execution ARN. The agent has read-only tools (fact retrieval). It has no tool with side effects.
- **Cost.** Per-second vCPU and memory; under $1 a month here.

### Bedrock AgentCore Gateway + Policy (Cedar)
- **Role.** The only path to a side effect: the calendar write and tracker writes. Also exposes the fact sheet and tracker as MCP tools.
- **Policy.** Calendar write permitted only when the event has no attendees and the source email was screened and classified `scheduling_confirmation`.
- **Why it exists with so few tools.** It is the enforcement point that lives outside the agent, which is the pattern the project demonstrates.

### Bedrock AgentCore Identity
- **Role.** Holds the Google refresh token in its vault (customer-managed KMS key) and issues access tokens to background jobs.
- **Config.** Google credential provider, user federation, `customParameters`: `access_type=offline`, `prompt=consent`. One standalone workload identity, fixed user ID. A small HTTPS callback completes the one-time consent with `CompleteResourceTokenAuth`.
- **Runtime flow.** `GetWorkloadAccessTokenForUserId` → `GetResourceOauth2Token` (`forceAuthentication=false`).
- **Gotchas.** Without the two custom parameters you get no refresh token. Google revokes a token after 6 months unused or on revocation; handle `invalid_grant` by raising a "Needs you" card.

### Bedrock AgentCore Evaluations
- **Role.** Online sampling of live traces; offline suite in the pipeline.
- **Gotcha.** The pricing page and the Price List API disagreed on token rates on 2026-12-09. Check before enabling at volume.

### Bedrock Guardrails
- **Role.** (1) Prompt-attack screening of postings and email. (2) Contextual grounding of rephrased text against the fact sheet.
- **Config.** Standard tier, which needs a cross-Region guardrail profile. Set `tierConfig` on **every** update; omitting it resets the guardrail to Classic. Grounding threshold starts near 0.7 and is calibrated by evals.
- **API.** `ApplyGuardrail` with blocks qualified `grounding_source` and `query`, plus the text to check. Limits: source 100,000 characters, query 1,000, checked text 5,000. Check per section.
- **Price per 1,000 text units.** Grounding $0.10; prompt attack $0.15 through `ApplyGuardrail`.
- **Gotcha.** Blocked content is written to invocation logs in plain text. Encrypt and set retention.

### Aurora Serverless v2 (PostgreSQL) + pgvector
- **Role.** Applications, postings, boards, decisions, submissions, email events, small embeddings.
- **Config.** Single-AZ, one `db.serverless` writer, min 0 ACU, Aurora Standard storage, Data API on. PostgreSQL 16.3 or later (16.13 deployed, at most 2 ACU). The schema is applied by versioned migrations through the Data API (D36).
- **Gotchas.** RDS Proxy and open connections block auto-pause. Resume takes about 15 s (30 s or more after a day paused): set timeouts of at least 30 s and retry. Keep the database off the tracker's first paint, or show a "waking up" state.
- **Data API gotchas.** A paused cluster answers `DatabaseResumingException`; the call did not run, so retry it (the posting store waits up to 55 s, and a resume from pause took about 20 s on 2026-12-14). The `TIMESTAMP` type hint takes no time zone, so send `timestamptz` values as ISO 8601 strings with their offset and `cast(:x as timestamptz)` in the SQL; read them back as `::text`, which carries the offset. Cast nullable and non-text parameters (`uuid`, `jsonb`, `int`) the same way, so a null still has a type. `BatchExecuteStatement` returns no per-row counts: check that rows exist before a batch update.
- **Cost.** About $2–15 a month idle; about $44 without auto-pause. $0.12 per ACU-hour while running, $0.10 per GB-month of storage, $0.20 per million I/O requests, Data API $0.35 per million requests.

### S3
- **Role.** Fact sheet versions, manifests, rendered files (keyed by hash), raw inbound email, posting snapshots.
- **Config.** Versioning on the fact-sheet bucket. SSE-KMS. Block public access. Resume downloads go through short-lived presigned URLs issued by the tracker API after the approval check.

### SES (inbound)
- **Role.** Receives mail forwarded by the Gmail filter.
- **Config.** A receiving subdomain with an MX record; receipt rule with the S3 action, then Lambda.
- **Gotchas.** Use the S3 action (40 MB), not SNS (150 KB). Gmail asks the forwarding address to confirm once; the confirmation email arrives at SES and must be read from S3.
- **Cost.** $0.10 per 1,000 emails.

### Amplify Hosting + Cognito
- **Role.** The tracker web app and its sign-in. One user.
- **Config.** Cognito user pool with sign-up disabled and MFA on. API Gateway with a Cognito authorizer in front of the tracker Lambdas.

### Observability and security
- **CloudWatch, X-Ray/ADOT.** One trace per application, keyed by execution ARN.
- **Bedrock invocation logging.** KMS-encrypted, with a retention period.
- **KMS, Secrets Manager.** Customer-managed key for the token vault and buckets; SerpApi key and Google client secret in Secrets Manager.
- **CloudTrail, Budgets.** Audit trail; the $50 `shortlist-monthly` budget emails at 80% and on a forecast overrun. Its action (D39) attaches `shortlist-spend-stop` to the intake roles at $45 actual. Budgets reads the bill hours late, so the first stop is the spend count in code. An action that has fired stays until reversed in the Budgets console.

### CDK, deployed by GitHub Actions (D32)
- **Role.** All infrastructure as TypeScript, one stack per concern. GitHub Actions runs `cdk synth` and `cdk diff` on pull requests and `cdk deploy` on merges to `main`, with the eval suite between dev and prod.
- **Configuration.** IAM OIDC identity provider for `token.actions.githubusercontent.com` with audience `sts.amazonaws.com`. A deploy role whose trust policy requires `sub` to match this repository on `main` (or a named environment), allowed only to assume the CDK bootstrap roles. `cdk bootstrap` once per account and region.
- **Gotchas.** A deploying workflow needs `permissions: id-token: write`, and only that job should have it. Pin `aws-actions/configure-aws-credentials` to a commit like the other actions. Never widen the trust policy's `sub` to a wildcard over the whole repository: that would let any branch deploy.
- **Cost.** GitHub Actions minutes are free for a public repository; OIDC, IAM and CloudFormation cost nothing. Bootstrap creates a small S3 bucket and an ECR repository, which cost cents a month.

## External

### ATS job-board APIs (no key)
| ATS | Endpoint | Change detection | Notes |
|---|---|---|---|
| Greenhouse | `boards-api.greenhouse.io/v1/boards/{token}/jobs` | ETag; `updated_at` | `?content=true` is large (10 MB on big boards): fetch per job. `/jobs/{id}?questions=true` returns the form's questions |
| Lever | `api.lever.co/v0/postings/{site}?mode=json` | ETag; content hash (no `updatedAt`) | robots.txt asks for 1 s between requests; README allows third-party use |
| Ashby | `api.ashbyhq.com/posting-api/job-board/{name}?includeCompensation=true` | ETag; content hash | Cached 60 s at the edge; use gzip |
| SmartRecruiters | `api.smartrecruiters.com/v1/companies/{id}/postings` | ETag | robots.txt disallows bots: targeted companies only, daily |
| Workable | `apply.workable.com/api/v1/widget/accounts/{slug}` | Content hash | No caching headers; daily |

Etiquette for all: descriptive User-Agent, `If-None-Match`, gzip, one request per host at a time, at least 1 s apart, honor `Retry-After`, back off 1/5/30 minutes.

### SerpApi (Google Jobs)
- **Role.** Board discovery only.
- **Limits.** Free: 250 searches a month, 50 an hour. One search = one page of up to 10 results. Cached (1 hour) and failed searches are free. $25 for 1,000 if ever needed.
- **Design.** Behind a `GoogleJobsProvider` interface so JSearch (free: 200 requests a month) or SearchAPI.io can be swapped in.

### Google Workspace
- **Role.** Source of forwarded mail (a Gmail filter) and the target calendar.
- **Config.** A Google Cloud project owned by the Workspace org; OAuth consent screen user type **Internal** (no verification, no 100-user cap, no 7-day token expiry); Calendar API enabled; scope `https://www.googleapis.com/auth/calendar.app.created`. If the admin console restricts Calendar API access, mark the app Trusted.
