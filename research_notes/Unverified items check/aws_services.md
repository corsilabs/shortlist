# AWS services check: single-user agentic job-application system (us-east-1)

Checked 2026-12-09. Primary sources only: aws.amazon.com pricing pages, docs.aws.amazon.com, AWS What's New, AWS blogs, and the AWS Price List API (`pricing.us-east-1.amazonaws.com`, publication date 2026-12-04). The Price List API serves the same rate tables the pricing pages render, but in machine-readable form. Several pricing pages render their rate tables with JavaScript, and the page fetch returned no rates for those. In those cases the rates were read from the Price List API.

## Summary table

| # | Item | Verdict | Current value (us-east-1) | Source URL | Design implication |
|---|---|---|---|---|---|
| 1a | Aurora Serverless v2 PostgreSQL scales to 0 ACU (auto-pause) | Confirmed | Min capacity 0 ACU. Launched 2024-11-20. Needs Aurora PostgreSQL 13.15+, 14.12+, 15.7+ or 16.3+. Idle timeout 300 s to 86,400 s. | https://aws.amazon.com/about-aws/whats-new/2024/11/amazon-aurora-serverless-v2-scaling-zero-capacity/ ; https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2-auto-pause.html | Viable. Set MinCapacity=0. Use a single-AZ cluster with one `db.serverless` writer. |
| 1b | Resume latency | Confirmed | About 15 s typical. After more than 24 h paused: 30 s or more ("deeper sleep"). | https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2-auto-pause.html | Set client connect timeouts to at least 30 s and retry. The first DB call of the day is slow, so keep DB access off any latency-sensitive path. |
| 1c | Price per ACU-hour and per GB-month | Confirmed | Standard: $0.12 per ACU-hour, $0.10 per GB-month, $0.20 per 1M I/Os. I/O-Optimized: $0.16 per ACU-hour (Price List; the pricing-page example shows $0.156) and $0.225 per GB-month. Backup: free up to 100% of cluster size, then $0.021 per GB-month. | https://aws.amazon.com/rds/aurora/pricing/ ; Price List API `AmazonRDS` | Use Aurora Standard. I/O-Optimized adds cost at this volume. |
| 1d | Mostly idle DB with about 1 GB | Confirmed (estimate) | About $2–15 per month (storage $0.10 plus active ACU-hours). Without auto-pause (0.5 ACU floor): about $44 per month. | Derived from 1a and 1c | Auto-pause is worth about $30–40 per month. Its value depends on avoiding anything that keeps connections open (see 1f). |
| 1e | pgvector on Aurora PostgreSQL | Confirmed | pgvector 0.8.2 on Aurora PostgreSQL 16.15 and 17.11. The extension matrix is per engine version and has no separate Serverless v2 column. | https://docs.aws.amazon.com/AmazonRDS/latest/AuroraPostgreSQLReleaseNotes/AuroraPostgreSQL.Extensions.html | Store embeddings in the same Postgres. Use engine 16.15 or 17.x. |
| 1f | RDS Proxy or Data API keeps it awake | Partly true | RDS Proxy: yes. "the proxy maintains an open connection to each DB instance… won't automatically pause." Data API: no. Each request resumes the writer, and only frequent requests prevent pausing. Other blockers: open user connections, logical replication, zero-ETL, being a global-database primary, mixed provisioned instances. `pg_cron` jobs are skipped while paused. | https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2-auto-pause.html | Don't use RDS Proxy. Prefer the Data API, or close connections after each Lambda invocation, because a warm Lambda holding an open connection blocks the pause. Don't use `pg_cron`; schedule with EventBridge. |
| 1g | Aurora DSQL as an alternative | Confirmed (pricing); refuted (for pgvector) | $8 per 1M DPU and $0.33 per GB-month. Free each month: 100k DPU and 1 GB. No DPU charge when idle. The supported data types list no `vector` type. | https://aws.amazon.com/rds/aurora/dsql/pricing/ ; https://docs.aws.amazon.com/aurora-dsql/latest/userguide/working-with-postgresql-compatibility-supported-data-types.html | About $0 per month at this volume. You give up pgvector, so similarity search moves into application code. |
| 1h | DynamoDB as an alternative | Confirmed (pricing) | On-demand: $0.625 per 1M write request units, $0.125 per 1M read request units, $0.25 per GB-month after 25 GB free. | Price List API `AmazonDynamoDB` (https://aws.amazon.com/dynamodb/pricing/on-demand/) | Pennies per month. No vector index, so you would brute-force cosine similarity in Lambda over a few thousand embeddings. |
| 2a | Current Claude models on Bedrock in us-east-1 | Confirmed (partly, on naming) | Claude 5.x model cards: Fable 5.2, Mythos 5.2, Haiku 5.5, Sonnet 5.5, Opus 5.5, Fable 5.1, Mythos 5.1, Opus 5, Sonnet 5, Mythos 5, Fable 5. Claude 4.x is still listed (Opus 4.8, 4.7, 4.6, Sonnet 4.6, Haiku 4.5, …). The 5.5 models are not available in-Region in us-east-1. Use a Geo profile (`us.`) or a Global profile (`global.`). | https://docs.aws.amazon.com/bedrock/latest/userguide/model-cards.html ; https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-5-5.html | The guess "Opus 5.5, Sonnet 5.5, Haiku 5.5" is correct. Use the IDs `us.anthropic.claude-haiku-5-5` and `us.anthropic.claude-sonnet-5-5` (or `global.`). |
| 2b | On-demand $/MTok (input/output) | Confirmed | Global profile: Haiku 5.5 $0.10/$0.50; Sonnet 5.5 $2.00/$10.00; Opus 5.5 $4.00/$20.00. Geo `us.` profile (+10%): Haiku 5.5 $0.11/$0.55; Sonnet 5.5 $2.20/$11.00; Opus 5.5 $4.40/$22.00. Haiku 5.5 prompts over 100k tokens cost 5× more. | Price List API `AmazonBedrockFoundationModels` (rendered at https://aws.amazon.com/bedrock/pricing/) | The Global profile is 9% cheaper. Choose `us.` only if US data residency matters. |
| 2c | Prompt-caching prices | Confirmed | Sonnet 5.5 (Global / `us.`): 5-minute write $2.50/$2.75, 1-hour write $4.00/$4.40, read $0.10/$0.11. Haiku 5.5: write $0.125/$0.1375, 1-hour write $0.20/$0.22, read $0.01/$0.011. Opus 5.5: write $5.00/$5.50, 1-hour write $8.00/$8.80, read $0.20/$0.22. Minimum 512 tokens per checkpoint, at most 4 checkpoints. | Price List API; Sonnet 5.5 model card | Cache the master resume plus instructions. A read costs 5% of normal input. |
| 2d | Batch inference discount | Refuted (for the 5.5 models) | The 5.5 model cards show "Batch: not supported". The batch-supported model table includes Opus 5, Sonnet 4.6 and Haiku 4.5, but no 5.5 model. The price list has no batch SKUs for 5.5 models. | https://docs.aws.amazon.com/bedrock/latest/userguide/batch-inference-supported.html ; 5.5 model cards | Don't plan on a 50% batch discount. Haiku 4.5 batch ($0.50/$2.50 Global) still costs more than Haiku 5.5 on-demand. |
| 2e | Cross-region inference profiles | Confirmed | 5.5 models in us-east-1: Geo and Global only. The `us.` profile routes to us-east-1, us-east-2 and us-west-2. Docs say these are "inference profiles with limited model selection". | Sonnet 5.5 / Haiku 5.5 / Opus 5.5 model cards | Required, not optional. Guardrails work on `bedrock-runtime` but not on `bedrock-mantle`. |
| 3a | Step Functions optimized integration that invokes an AgentCore **Runtime** agent | Partly true | The only optimized integration is the **harness**: `arn:aws:states:::bedrockagentcore:invokeHarness`, Request Response only (no `.sync` or `.waitForTaskToken`), 15-minute Task cap. Invoking a Runtime agent goes through the **AWS SDK integration**: `arn:aws:states:::aws-sdk:bedrockagentcore:invokeAgentRuntime`. Its unsupported operations are only InvokeCodeInterpreter, InvokeAgentRuntimeCommand and InvokeHarness. | https://docs.aws.amazon.com/step-functions/latest/dg/connect-bedrockagentcore.html ; https://docs.aws.amazon.com/step-functions/latest/dg/supported-services-awssdk.html | Use `aws-sdk:bedrockagentcore:invokeAgentRuntime` for a custom Runtime agent, or `bedrockagentcore:invokeHarness` for a config-only harness. IAM for the SDK integration is not auto-generated. |
| 3b | GA or preview | Partly true | The harness integration launched 2026-06-03 with the harness "currently in preview". The harness is now GA ("available in GA across all regions"), and the Step Functions page carries no preview label. The SDK integration has been GA throughout. | https://aws.amazon.com/about-aws/whats-new/2026/06/aws-step-functions-agentcore/ ; https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness.html | Safe to build on. |
| 3c | `.waitForTaskToken` for a 14-day human approval | Confirmed | Standard workflow: maximum execution time 1 year, maximum task time 1 year, idle time 1 year. A callback task waits "until the execution reaches the one year service quota". Set `HeartbeatSeconds` or `TimeoutSeconds` (for example 1,209,600 s = 14 days). Express: 5 minutes, Request Response only. | https://docs.aws.amazon.com/step-functions/latest/dg/service-quotas.html ; https://docs.aws.amazon.com/step-functions/latest/dg/connect-to-resource.html | Use a Standard workflow. Put the approval wait on an SQS, SNS, Lambda or EventBridge `.waitForTaskToken` task with TimeoutSeconds=1209600, not on the AgentCore task. |
| 4a | `ApplyGuardrail` API | Confirmed | `POST /guardrail/{id}/version/{v}/apply`, `source` INPUT or OUTPUT, `content[]` with qualifiers, `outputScope` INTERVENTIONS or FULL. The response includes `usage.contextualGroundingPolicyUnits`. | https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_ApplyGuardrail.html | Run guardrails standalone, decoupled from model calls. |
| 4b | Contextual grounding standalone through ApplyGuardrail | Confirmed | Supply blocks qualified `grounding_source` and `query`, plus an unqualified (or `guard_content`) block to check. Limits: source 100,000 characters, query 1,000, response **5,000** characters. Thresholds 0–0.99. | https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-contextual-grounding-check.html | A full resume plus cover letter usually exceeds 5,000 characters, so check each document or section separately. |
| 4c | Standard versus Classic tier | Confirmed | Standard requires a cross-Region guardrail profile. It handles reasoning and conversational responses, supports more languages and adds prompt-leakage detection. Classic: strict grounding, English, French and Spanish only. Standard grounding is available in us-east-1. The default is Classic. `UpdateGuardrail` without `tierConfig` resets to Classic. Pricing is the same for both tiers. | https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-tiers.html ; https://aws.amazon.com/bedrock/pricing/ | Use Standard for grounding, because tailored drafts paraphrase rather than restate the source. Start thresholds near 0.7 and tune them. |
| 4d | Price per 1,000 text units | Confirmed | Contextual grounding $0.10. Prompt attack through ApplyGuardrail is billed as a content filter at $0.15 (content filters $0.15, denied topics $0.15, sensitive info $0.10, word filters free). Through the new InvokeGuardrailChecks API, prompt attack can be called alone for $0.08. One text unit is at most 1,000 characters. | https://aws.amazon.com/bedrock/pricing/ ; Price List API `AmazonBedrock` | Screen scraped postings for prompt injection with InvokeGuardrailChecks prompt-attack ($0.08). |
| 5 | AgentCore pricing | Confirmed (one discrepancy) | Runtime: $0.1276 per vCPU-hour and $0.0169 per GB-hour (arm, v2). Billed per second. No CPU charge during I/O wait. Idle memory reclaimed after 120 s. Gateway: $0.005 per 1k invocations, $0.025 per 1k search calls, $0.02 per 100 tools indexed per month. Identity: $0.010 per 1k tokens or API keys, free when used through Runtime or Gateway. Evaluations: $0.50 per 1k orchestration tasks plus $0.20/$1.00 per 1M tokens (the Price List API still shows $2.40/$12 per 1M and $0.0015 per custom evaluation). No separate harness charge. | https://aws.amazon.com/bedrock/agentcore/pricing/ ; https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness.html | About $1 per month. Browser is a separately billed tool that nothing else requires (see section 5). |

---

## 1. Aurora Serverless v2 PostgreSQL idle cost

### Auto-pause (scale to 0 ACU)

**Verdict: confirmed.**

- AWS announced it on 2024-11-20: Aurora Serverless v2 "now supports scaling to 0 Aurora Capacity Units (ACUs)" (What's New). AWS now calls the product "Aurora serverless".
- **Engine requirement:** Aurora PostgreSQL 16.3, 15.7, 14.12 or 13.15 or later.
- **How to turn it on:** set `MinCapacity=0`.
- **`SecondsUntilAutoPause`:** 300 s minimum (the default) to 86,400 s maximum.
- **Billing while paused:** "While an Aurora serverless instance is auto-paused, its instance charge is zero." Storage is still billed.

### Resume latency

**Verdict: confirmed.**

- **Typical resume:** about 15 seconds. The docs recommend client timeouts longer than 15 s, for example JDBC `connectTimeout` and `sslResponseTimeout`.
- **After more than 24 h paused:** the instance can enter a "deeper sleep". Resume can then take 30 s or more, about the same as a reboot. The docs recommend timeouts of 30 s or more.
- **Burst connections:** if many connections arrive during a resume, some can fail. The docs recommend retry logic, for example 3 retries.
- **Wake-ups for maintenance:** maintenance and parameter-group changes wake the instance. Aurora then waits at least 20 minutes before pausing it again. This adds a few unplanned ACU-hours per month.

### Pricing in us-east-1

**Verdict: confirmed.** Values are from the Price List API `AmazonRDS`; the page is https://aws.amazon.com/rds/aurora/pricing/.

| Item | Aurora Standard | Aurora I/O-Optimized |
|---|---|---|
| Compute | $0.12 per ACU-hour | $0.16 per ACU-hour (see note) |
| Storage | $0.10 per GB-month | $0.225 per GB-month |
| I/O | $0.20 per 1M requests | Included |

- **I/O-Optimized compute:** the price list says $0.16, while the pricing-page example uses $0.156.
- **Backup storage:** free up to 100% of cluster storage, then $0.021 per GB-month.

### Monthly cost for a mostly idle database with about 1 GB

**Verdict: confirmed (estimate).**

- **Storage:** 1 GB × $0.10 = **$0.10**.
- **Compute:** depends on awake hours. In the docs' own metrics example, a resumed instance ran at 2–4 ACU during the 5-minute idle window before pausing again.

| Scenario | ACU-hours per month | Compute | Total |
|---|---|---|---|
| Low: about 1 h awake per day at about 0.5 ACU | about 15 | $1.80 | about $2 |
| Mid: about 2 h awake per day at about 1 ACU | about 60 | $7.20 | about $7 |
| High: about 4 h awake per day at about 1 ACU | about 120 | $14.40 | about $15 |
| Reference: no auto-pause, 0.5 ACU floor | 365 | $43.80 | about $44 |

- **I/O:** a few million I/Os at most, so under $1.
- **Backups:** free within 100% of cluster size.

### pgvector

**Verdict: confirmed.**

- The Aurora PostgreSQL extension matrix lists pgvector 0.8.2 for 16.15/16.14 and for 17.11/17.10.
- The matrix is per engine version. Serverless v2 is an instance class (`db.serverless`), not a separate engine, so the same extensions apply. That last point is an inference, because the matrix has no Serverless column.

### What keeps it awake

**Verdict: partly true.** RDS Proxy keeps it awake. The Data API does not, by itself.

- **RDS Proxy:** "If your Aurora cluster has an associated RDS Proxy, the proxy maintains an open connection to each DB instance in the cluster. Thus, any Aurora serverless instances in such a cluster won't automatically pause."
- **Data API:** "If you send a request to your cluster through the RDS Data API, Aurora resumes the writer instance if it's paused." The troubleshooting section adds that apps using the Data API or Lambda functions can keep the instance awake only if they send requests often enough that it is "never idle long enough to pause".
- **Other blockers:**
  - any open user-initiated connection, including idle ones from a warm Lambda or an IDE
  - logical replication enabled
  - zero-ETL integration to Redshift
  - being the primary of a global database
  - any provisioned instance in the cluster
  - Babelfish T-SQL port activity
- **Not blockers:** Aurora's own health-check connections.
- **Scheduled jobs:** `pg_cron` jobs are not run while paused, and they are canceled if a pause starts while they run. Autovacuum is also canceled on pause.

**What this means for the design:**

- Access the database through the Data API from Lambda or the agent, or open and close a connection on every call. Never pool connections in warm Lambdas.
- Don't use RDS Proxy.
- Schedule housekeeping with EventBridge Scheduler and Lambda, not `pg_cron`.
- Set `SecondsUntilAutoPause` to about 600–900 s, so one run of scoring and drafting doesn't cause repeated pause and resume cycles.

### Comparison for this workload (a few hundred postings per week plus small embeddings)

| Option | Idle and monthly cost | Vector support | Fit |
|---|---|---|---|
| Aurora Serverless v2 PostgreSQL with auto-pause | About $2–15 per month. The cold start is about 15 s, or 30 s or more after a day idle. | pgvector 0.8.2 (HNSW and IVFFlat) | Best if you want SQL plus vector search in one store. The cost depends on how disciplined the connection handling is. |
| Aurora DSQL | No DPU charge when idle. $8 per 1M DPU and $0.33 per GB-month after the free 100k DPU and 1 GB each month. Likely about $0–1 per month. | No: the supported data types list no `vector` type | Cheapest PostgreSQL-compatible option with no cold start. Embeddings would be stored as `bytea` or JSON and similarity computed in code. Limits: 3,000 rows per transaction, optimistic concurrency with retries, no temporary tables. |
| DynamoDB on-demand | $0.625 per 1M write units, $0.125 per 1M read units, 25 GB storage free. Pennies per month. | None native | Cheapest and simplest. Fine for a few thousand items, with similarity brute-forced in Lambda. Loses ad hoc SQL. |

The vector set is small: about 1,300 postings per month. Brute-force similarity in application code is cheap, so pgvector is a convenience rather than a requirement. If SQL reporting isn't needed, DynamoDB or DSQL saves about $5–15 per month and removes the cold-start problem.

---

## 2. Claude models on Amazon Bedrock

### Which models are available in us-east-1

**Verdict: confirmed.**

The models-at-a-glance page lists these Claude 5.x model cards:

- Claude Fable 5.2
- Claude Mythos 5.2
- Claude Haiku 5.5
- Claude Sonnet 5.5
- Claude Opus 5.5
- Claude Fable 5.1
- Claude Mythos 5.1
- Claude Opus 5
- Claude Sonnet 5
- Claude Mythos 5
- Claude Fable 5

Claude 4.x cards are still listed: Opus 4.8, 4.7, 4.6, Sonnet 4.6, Haiku 4.5, Opus 4.5, Sonnet 4.5, Sonnet 4 and Opus 4.1. Claude 3 Haiku is also listed.

The Bedrock pricing page notes that Mythos models are non-GA and gated.

| Model | Model ID | Launched | Context / max output | us-east-1 access | Default effort |
|---|---|---|---|---|---|
| Claude Haiku 5.5 | `anthropic.claude-haiku-5-5` | 2026-10-07 | 1M / 128K | Geo `us.anthropic.claude-haiku-5-5` or Global `global.anthropic.claude-haiku-5-5`. No in-Region option. | medium |
| Claude Sonnet 5.5 | `anthropic.claude-sonnet-5-5` | 2026-09-28 | 1M / 128K | Geo `us.…` or Global `global.…`. No in-Region option. | high |
| Claude Opus 5.5 | `anthropic.claude-opus-5-5` | 2026-09-22 | 1M / 128K | Geo `us.…` or Global `global.…`. In-Region only in eu-west-2. `bedrock-mantle` is in-Region in us-east-1. | medium |

All three are billed through AWS Marketplace and appear under the model provider in Cost Explorer.

On `bedrock-runtime`, all three support Guardrails, explicit prompt caching, structured outputs and Converse/Invoke/Messages. Guardrails are not supported on `bedrock-mantle`.

Two further notes:

- **Opus 5.5 and Sonnet 5.5:** `tool_choice` supports only `auto` and `none`.
- **Sonnet 5.5:** thinking can't be turned off with `disabled`. Use `between_tools` instead, which works only at `high` effort or below.

### On-demand prices per 1M tokens

**Verdict: confirmed.** Values are from the Price List API `AmazonBedrockFoundationModels`, us-east-1 SKUs.

| Model | Global input | Global output | Geo `us.` input | Geo `us.` output |
|---|---|---|---|---|
| Haiku 5.5 (prompts of 100k tokens or fewer) | $0.10 | $0.50 | $0.11 | $0.55 |
| Haiku 5.5 long context (prompts over 100k) | $0.50 | $2.50 | $0.55 | $2.75 |
| Sonnet 5.5 | $2.00 | $10.00 | $2.20 | $11.00 |
| Opus 5.5 | $4.00 | $20.00 | $4.40 | $22.00 |
| For reference: Sonnet 5 | $2.00 | $10.00 | $2.20 | $11.00 |
| For reference: Opus 5 | $5.00 | $25.00 | $5.50 | $27.50 |
| For reference: Haiku 4.5 | $1.00 | $5.00 | $1.10 | $5.50 |
| For reference: Sonnet 4.6 | $3.00 | $15.00 | $3.30 | $16.50 |

### Prompt caching

**Verdict: confirmed.**

| Model | 5-minute write (Global / `us.`) | 1-hour write | Read |
|---|---|---|---|
| Haiku 5.5 | $0.125 / $0.1375 | $0.20 / $0.22 | $0.01 / $0.011 |
| Sonnet 5.5 | $2.50 / $2.75 | $4.00 / $4.40 | $0.10 / $0.11 |
| Opus 5.5 | $5.00 / $5.50 | $8.00 / $8.80 | $0.20 / $0.22 |

- The pricing page says Sonnet 5.5 cache-read pricing "drops 50%" from 2026-10-07. The current $0.10 read price reflects that.
- Model cards: minimum 512 tokens per checkpoint, at most 4 checkpoints per request, TTL 5 minutes or 1 hour, checkpoints allowed in system, messages and tools.
- Implicit prompt caching is not supported. Caching is explicit only.

### Batch inference discount

**Verdict: refuted for the 5.5 models.**

- The model cards' Service Tiers tables show "Batch: not supported" for Haiku 5.5, Sonnet 5.5 and Opus 5.5. Priority, Flex and Reserved are also not supported. Only Standard is available.
- The batch-supported models page lists Claude Opus 5, Sonnet 4.6, Haiku 4.5, Opus 4.6, Opus 4.5, Sonnet 4.5 and Sonnet 4, but no 5.5 model.
- The us-east-1 price list has batch SKUs (50% off) for Opus 5, Sonnet 4.6 and Haiku 4.5 only.

### Cross-region inference profiles

**Verdict: confirmed and required.** From us-east-1, the 5.5 models are reachable only through:

- the Geo profile `us.anthropic.*`, which routes to us-east-1, us-east-2 and us-west-2, or
- the Global profile `global.anthropic.*`, which routes worldwide.

The Global profile is about 9% cheaper. The docs flag these profiles as "inference profiles with limited model selection".

---

## 3. Step Functions and Bedrock AgentCore

### Is there an optimized integration that invokes an AgentCore Runtime agent?

**Verdict: partly true.**

- **Optimized integration (harness only):** "Invoke Amazon Bedrock AgentCore harness with Step Functions".
  - Resource: `arn:aws:states:::bedrockagentcore:invokeHarness`, with arguments `HarnessArn`, `RuntimeSessionId`, `Messages`, and optional `Model`, `SystemPrompt`, `Tools`, `MaxIterations` and `TimeoutSeconds`.
  - "Only the Request Response integration pattern is supported. The Run a Job (.sync) and Wait for a Callback with Task Token patterns are not supported."
  - The Task has a hard 900-second cap. The harness keeps running after a Step Functions timeout or stop.
  - Only the final assistant text is returned. Tool use and reasoning blocks are dropped.
- **Runtime agent through the AWS SDK integration:**
  - Resource: `arn:aws:states:::aws-sdk:bedrockagentcore:invokeAgentRuntime`, under the general `arn:aws:states:::aws-sdk:bedrockagentcore:[apiAction]`.
  - The SDK-integrations page lists the unsupported operations as only `InvokeCodeInterpreter`, `InvokeAgentRuntimeCommand` and `InvokeHarness`. `InvokeAgentRuntime` is therefore available.
  - AWS SDK integrations support Request Response and `.waitForTaskToken` (Standard), not `.sync`. Using `.waitForTaskToken` requires the API to have a parameter field that can carry the token. With `InvokeAgentRuntime`, the token would go inside the payload, and the agent would call `SendTaskSuccess` itself. This is an inference from the general rule, not a documented AgentCore example.
  - IAM permissions are not auto-generated. Add `bedrock-agentcore:InvokeAgentRuntime` yourself.
- **The opposite direction** (agent calls a state machine) is the AgentCore Gateway Step Functions connector, released October 2026.

### GA or preview

**Verdict: partly true.**

- The What's New post of 2026-06-03 introduced the harness integration while the harness was "currently in preview" in us-east-1, us-west-2, eu-central-1 and ap-southeast-2.
- The AgentCore harness docs now say it "is available in GA across all regions", with "no separate harness charge". The release notes mark harness GA in June 2026.
- The Step Functions page has no preview label.
- The AWS SDK integration is a standard GA mechanism.

### `.waitForTaskToken` for a human approval of up to 14 days

**Verdict: confirmed.**

- **Standard workflow limits** (all hard quotas): maximum execution time 1 year, maximum execution idle time 1 year, maximum task execution time 1 year, maximum time a task can stay queued 1 year. History is capped at 25,000 events and retained for 90 days after the execution closes.
- **How long a callback waits:** "A task that is waiting for a task token will wait until the execution reaches the one year service quota." Use `HeartbeatSeconds` or `TimeoutSeconds` to bound the wait.
- **Express workflows:** 5-minute maximum and Request Response only, so they can't host the approval.
- **Token rules:**
  - The token must be returned by a principal in the same AWS account.
  - A timed-out callback task gets a new token on retry.
  - Payloads are limited to 256 KiB.

**What this means for the design:**

- Run the approval inside a Standard workflow on an SQS, SNS, Lambda or EventBridge `.waitForTaskToken` task, with `TimeoutSeconds: 1209600`.
- Store the token next to the draft row, and have the approval UI call `SendTaskSuccess` or `SendTaskFailure`.
- Catch `States.Timeout` to auto-expire stale drafts.
- Don't use the AgentCore harness task for the wait, because it doesn't support callbacks.

---

## 4. Bedrock Guardrails

### ApplyGuardrail

**Verdict: confirmed.**

- Request: `POST /guardrail/{guardrailIdentifier}/version/{guardrailVersion}/apply` with `source` (`INPUT` or `OUTPUT`, required), `content[]` (required) and `outputScope` (`INTERVENTIONS` or `FULL`).
- Response: `action` (`NONE` or `GUARDRAIL_INTERVENED`), `assessments[].contextualGroundingPolicy.filters[]` (with score and threshold), and `usage.contextualGroundingPolicyUnits`.

### Contextual grounding standalone through ApplyGuardrail

**Verdict: confirmed.**

- "Using contextual grounding check with ApplyGuardrail is similar to using it with the Converse APIs… you must also provide an extra content block with the content to be guarded."
- Use qualifiers `grounding_source` and `query`. The block to check is unqualified or `guard_content`.
- Blocks qualified only `grounding_source` or `query` are excluded from all other policies.
- Limits: grounding source 100,000 characters, query 1,000, response 5,000.
- Multiple `grounding_source` blocks are combined and evaluated together.

### Standard versus Classic tier

**Verdict: confirmed.**

- **Which policies have tiers:** content filters and prompt attacks, denied topics, and contextual grounding.
- **Standard:** more robust; handles reasoning and conversational responses; gives more consistent scores for paraphrases; supports more languages; adds prompt-leakage detection; enhanced handling of code. It requires cross-Region inference (`crossRegionConfig.guardrailProfileIdentifier`). Standard grounding is available in us-east-1 and 10 other Regions.
- **Classic:** strict grounding only, where reasonable inferences lower the score. English, French and Spanish only.
- **Default:** Classic. `UpdateGuardrail` without `tierConfig` resets the tier to Classic.
- **Threshold guidance:** the docs suggest about 0.7 for grounding and relevance on Standard for conversational or reasoning use.
- **Pricing:** "The pricing is the same for both standard tier and classic tier."

### Prices per 1,000 text units (one text unit is at most 1,000 characters)

**Verdict: confirmed.** Values are from the pricing page and the Price List API.

| Policy | Through ApplyGuardrail / Converse | Through InvokeGuardrailChecks (detect-only, no guardrail resource) |
|---|---|---|
| Contextual grounding | $0.10 | Not offered |
| Prompt attack | Part of content filters: $0.15 | $0.08 |
| Content filters (text) | $0.15 | $0.07 |
| Denied topics | $0.15 | Not offered |
| Sensitive information (PII) | $0.10 (regex is free) | $0.10 |
| Word filters | Free | Not offered |
| Automated Reasoning | $0.17 per policy | Not offered |

InvokeGuardrailChecks launched in June 2026 (What's New 2026/06). It is available in us-east-1. Scores are discrete steps from 0 to 1.0.

**What this means for the design:**

- Use Standard-tier contextual grounding on each draft. Tailored resumes rephrase the source, so Classic tier would over-block.
- Split long drafts into chunks of 5,000 characters or fewer.
- Use InvokeGuardrailChecks prompt-attack on scraped job-posting text before it reaches the agent. Postings are untrusted input.

---

## 5. AgentCore pricing (one line each)

Source: https://aws.amazon.com/bedrock/agentcore/pricing/, cross-checked against the Price List API `AmazonBedrockAgentCore`.

- **Runtime:** $0.1276 per vCPU-hour and $0.0169 per GB-hour (arm, v2, consumption pricing). x86 is $0.1505 and $0.0199. Billed per second with a 1-second minimum and a 128 MB memory minimum. No CPU charge during I/O wait. Idle memory is reclaimed after 120 s. A committed baseline is optional ($0.0997 and $0.0132).
- **Gateway:** $0.005 per 1,000 tool invocations, $0.025 per 1,000 search calls, $0.02 per 100 tools indexed per month. The first 5,000 web-search queries each month are free (release notes, November 2026).
- **Identity:** $0.010 per 1,000 tokens or API keys requested for non-AWS resources. There is no extra charge when used through AgentCore Runtime or Gateway.
- **Evaluations:** $0.50 per 1,000 orchestration tasks (one per evaluator per job), plus built-in-evaluator model tokens at $0.20 per 1M input and $1.00 per 1M output. Custom-evaluator model or Lambda costs are billed separately.
  - **Discrepancy:** the Price List API, published 2026-12-04, still shows built-in evaluator tokens at $2.40/$12.00 per 1M (tier 1) or $1.80/$9.00 (tier 2), and $0.0015 per custom evaluation.
  - Treat the pricing page as current, and verify on the first bill.
- **Harness:** no separate charge. You pay for the underlying Runtime, Memory, Gateway and other capabilities it uses.

### Is AgentCore Browser still needed?

**Verdict: confirmed, it is not needed.**

- Browser is a separately billed built-in tool: $0.0895 per vCPU-hour and $0.00945 per GB-hour, charged only for browser sessions.
- Runtime, Gateway, Identity and Evaluations pricing and docs show no dependency on it.
- In the harness, Browser is one optional tool among Gateway, MCP and Code Interpreter.
- The Step Functions harness sample that uses the browser is optional.
- The Claude models' `browser_toolset_20260801` is a client-side tool type, not AgentCore Browser.

If you drop web automation, don't configure any Browser tool, and AgentCore Browser charges stay at zero. That this breaks nothing else is an inference: no source says that any other AgentCore component needs Browser.

---

## Rough monthly cost estimate (us-east-1, USD)

### Workload assumptions

Weekly volumes are converted to monthly at 52/12 = 4.33.

**Scoring**
- 300 postings per week = 1,300 per month, scored with Haiku 5.5.
- Each scoring call: about 3,000 input tokens and about 300 visible output tokens, plus about 500 thinking tokens at the default `medium` effort.

**Drafting**
- 40 drafts per week = about 173 per month, written with Sonnet 5.5 (mid-tier).
- Each draft: 15,000 input and 3,000 output tokens, as specified. The high-end figures add about 3,000 thinking tokens, since Sonnet 5.5 thinks by default at `high` effort.
- High case: one regeneration for 25% of drafts (deny, then regenerate once).

**Pricing basis**
- Prices use the Geo `us.` profile. The Global profile is about 9% cheaper.

**Grounding checks**
- About 3 ApplyGuardrail calls per draft, because the response limit is 5,000 characters.
- Each call uses about a 60,000-character source (resume plus posting).
- **Not verified:** whether the grounding source and query count toward billed text units. The range below covers both cases (only the response billed, or everything billed).

**Prompt-attack screening**
- Every posting, about 6,000 characters, checked with InvokeGuardrailChecks.

**Database**
- Aurora Serverless v2 PostgreSQL with auto-pause and 1 GB, as in section 1.

**Orchestration**
- About 10,000 Step Functions state transitions per month at $0.000025 each.
- AgentCore Runtime sessions are short. CPU is mostly in I/O wait, about 1 GB memory per session.

### Estimate

| Line item | Low | Central | High | Basis |
|---|---|---|---|---|
| Scoring, Haiku 5.5 | $0.60 | $1.00 | $1.50 | 3.9M input × $0.11 + 0.4–1.0M output × $0.55 |
| Drafting, Sonnet 5.5 | $10.40 (Global, no thinking) | $17.20 | $21.50 | 2.6M input × $2.20 + 0.52M visible output × $11; thinking tokens and regeneration added in the high case |
| Contextual grounding, Standard tier | $0.30 | $2.00 | $4.30 | 173 drafts × 3 checks; $0.10 per 1k text units |
| Prompt-attack screening of postings | $0.60 | $0.60 | $1.20 | 7,800 text units × $0.08 per 1k (ApplyGuardrail content filter at $0.15 per 1k in the high case) |
| Aurora Serverless v2 PostgreSQL, auto-pause, 1 GB | $1.90 | $7.30 | $14.50 | $0.10 storage plus 15, 60 or 120 ACU-hours × $0.12 |
| Step Functions (Standard) | $0.20 | $0.25 | $0.40 | About 10k transitions × $0.000025 |
| AgentCore Runtime, Gateway and Identity | $0.50 | $1.00 | $2.00 | Short sessions; Gateway is about $0.02; Identity is free through Runtime or Gateway |
| **Total** | **about $15** | **about $29** | **about $45** | |
| Optional: AgentCore Evaluations, one built-in evaluator per draft | +$1 | +$1 | +$9 | At pricing-page rates about $0.90; at Price List rates about $9 |

### Sensitivities and levers

- **Caching the drafting prefix:** caching a stable 10,000-token prefix (master resume plus instructions) with the 1-hour TTL can cut drafting input from about $5.70 to about $1.50–2.00 per month, if drafts run in sessions.
- **Global profile:** using `global.` instead of `us.` saves about 9% on all model lines, if US-only routing isn't required.
- **Auto-pause:** without it (0.5 ACU floor), the database alone is about $44 per month.
- **Database alternatives:** DynamoDB or Aurora DSQL would make the database line about $0–1, at the cost of losing pgvector (see section 1).
- **Batch discount:** not available for the 5.5 models, so there is no batch lever.
- **Opus 5.5 instead of Sonnet 5.5 for drafting:** the drafting line becomes about $23 at minimum (Geo, before thinking tokens) and $34–43 with thinking and regeneration.
- **Not included:** CloudWatch, Secrets Manager, S3, Lambda, API Gateway and data transfer. All are expected to be well under $5 per month at this volume.
