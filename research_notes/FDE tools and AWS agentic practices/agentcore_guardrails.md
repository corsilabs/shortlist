# Amazon Bedrock AgentCore and Amazon Bedrock Guardrails: capabilities, limits, pricing, best practices (as of 2026-12-09)

Research date: 2026-12-09. AWS docs pages were fetched live on this date. Quota and pricing pages carry no "last updated" stamp, so treat every number as "current as of 2026-12-09" and re-check before committing a design. A secondary timeline aggregator (hidekazu-konishi.com, published 2026-12-09) was used for some announcement dates. Each of its rows links a primary AWS What's New URL. I did not open every one of those links myself, so I mark those dates "via aggregator".

---

## Q1. For each AgentCore service: what it does, GA/preview status and date, Regions, key quotas, pricing

### Takeaway
AgentCore went GA on 2025-10-13. Policy went GA on 2026-03-03 and Evaluations on 2026-03-31. Since then the platform has grown well past the original 9 services: managed "harness", Runtime V2 and Runtime Instances, Web Search, Payments, Agent Registry, and optimization (batch eval, A/B tests, recommendations). Pricing is consumption-based and per-second for compute (Runtime, Browser, Code Interpreter), with CPU not billed during I/O wait. Hard limits to design around:
- Runtime: 8-hour max session, 15-minute synchronous request timeout, 100 MB payload, 2 vCPU/8 GB default per session.
- Gateway: 100 targets per gateway (adjustable).
- Memory: 6 strategies per memory resource (not adjustable).
- Policy: 1,000 policies per engine and a 400 KB Cedar schema cap.

### Cited Findings

**Overall status and timeline**
- AgentCore preview launched 2025-07-16 with seven components in four Regions. It went GA on 2025-10-13 in nine Regions. — [AgentCore timeline (aggregator, citing AWS What's New)](https://hidekazu-konishi.com/entry/aws_history_and_timeline_amazon_bedrock_agentcore.html); primary: [What's New GA](https://aws.amazon.com/about-aws/whats-new/2025/10/amazon-bedrock-agentcore-available/)
- Policy and Evaluations entered preview on 2025-12-02 (re:Invent 2025). Policy went GA on 2026-03-03 (13 Regions at GA). — [What's New preview](https://aws.amazon.com/about-aws/whats-new/2025/12/amazon-bedrock-agentcore-policy-evaluations-preview); Policy GA date via aggregator citing [What's New](https://aws.amazon.com/about-aws/whats-new/2026/03/policy-amazon-bedrock-agentcore-generally-available/)
- Evaluations went GA on 2026-03-31. The GA release has 13 built-in evaluators covering response quality, safety, task completion and tool usage, plus online evaluation of live traces, on-demand evaluation for CI/CD, and custom LLM-based or Lambda code-based evaluators. "Ground Truth" was added for reference answers, behavioral assertions and expected tool sequences. It launched in 9 Regions: us-east-1, us-east-2, us-west-2, ap-south-1, ap-southeast-1, ap-southeast-2, ap-northeast-1, eu-central-1, eu-west-1. — [What's New, Evaluations GA](https://aws.amazon.com/about-aws/whats-new/2026/03/agentcore-evaluations-generally-available)

**Regions (from the current docs table, 2026-12-09)**
- Available in nearly all 24 listed Regions, including China (Beijing/Ningxia) and GovCloud (US-West): Runtime microVMs V1, Gateway, Identity, Built-in Tools (Browser/Code Interpreter) and Observability. — [Supported Regions](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-regions.html)
- Memory is not available in us-west-1, eu-south-1 (Milan), eu-south-2 (Spain), ap-southeast-5 (Malaysia), ap-south-2 (Hyderabad), ap-southeast-7 (Thailand) or China. It is available in GovCloud. — [Supported Regions](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-regions.html)
- Policy and Evaluations are available in all listed commercial Regions and GovCloud, but not China. — [Supported Regions](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-regions.html)
- Runtime V2 (ARM64) is available in most commercial Regions but not GovCloud or China. V2 x86_64 is available in a smaller subset. — [Supported Regions](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-regions.html)
- Web Search API is available in us-east-1, us-east-2, us-west-2, eu-west-1, ap-southeast-2 and ap-northeast-1. AWS Agent Registry is available in about 9 Regions plus GovCloud. — [Supported Regions](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agentcore-regions.html)

**Runtime: what it is**
- Runtime hosts agent or tool code. Each session runs in a dedicated microVM with isolated CPU, memory and filesystem. After termination the microVM is destroyed and its memory is sanitized. Session state is ephemeral; the docs say to use AgentCore Memory for durability. — [Runtime how it works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html)
- Supported protocols: HTTP, MCP, A2A, and WebSocket bidirectional streaming. AG-UI was added 2026-03-13 (via aggregator). — [Runtime how it works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html); [timeline](https://hidekazu-konishi.com/entry/aws_history_and_timeline_amazon_bedrock_agentcore.html)
- Runtime has two compute types:
  - **microVMs**, on platform V1 or V2. V2 became the default for new runtimes on 2026-11-12 (via aggregator), and the docs confirm "If you omit platformVersion... the runtime uses V2", except in GovCloud.
  - **Instances**: EC2 in your account, GA 2026-08-06, with sessions up to 14 days.
  — [Runtime how it works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html); [Quotas](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html)
- V2 restores each new instance from a snapshot, giving consistent cold starts regardless of image size. It supports images up to 10 GB (V1: 2 GB) and pins sessions to the invoking user (on by default, microVM V2 only). Create/update takes minutes, not seconds. — [Runtime how it works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html)
- V2 resource configurations set a committed baseline that can burst to 4x:
  - 1 GB / 0.25 vCPU baseline, peaking at 4 GB / 1 vCPU
  - 2 GB / 0.5 vCPU, peaking at 8 GB / 2 vCPU
  - 4 GB / 1 vCPU, peaking at 16 GB / 4 vCPU
  - 8 GB / 2 vCPU, peaking at 32 GB / 8 vCPU

  The default with no resource configuration is 2 vCPU / 8 GB, consumption-billed, with no burst above that. — [Runtime how it works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html)

**Runtime quotas** — all from [AgentCore Quotas](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html)

| Quota | Value | Adjustable? |
| --- | --- | --- |
| Active session workloads per account | 5,000 in us-east-1/us-west-2, 2,500 elsewhere | Yes |
| Agents per account | 1,000 | Yes |
| Versions per agent | 1,000 | Yes |
| Endpoints per agent | 10 | Yes |
| Docker image size (compressed) | 2 GB (V1) / 10 GB (V2) | No |
| Direct code zip | 250 MB compressed / 750 MB uncompressed | No |
| Environment variables | 4 KB total | No |
| Synchronous request timeout | 15 min | No |
| Request/response payload | 100 MB | No |
| Streaming chunk size | 10 MB | No |
| Streaming/WebSocket connection duration | 60 min | No |
| Async job duration | 8 h (microVMs) / 14 days (Instances) | No |
| WebSocket frame size | 64 KB | No |
| WebSocket frame rate | 250 frames/s | No |
| Concurrent connections per session (V2) | 150 + 50 per vCPU (250 at the 2 vCPU default) | No |
| Data-plane request rate | 1,000 TPS shared | Yes |
| New-session creation rate | 25 TPS | Yes |
| Control-plane mutation rate | 50 TPS | No |
| Idle session timeout (default) | 15 min | Yes, via `idleRuntimeSessionTimeout`, max 8 h |
| Max session lifetime (default) | 8 h | Yes, via `maxLifetime`, max 8 h on microVMs, 14 days on Instances |
| Managed session storage | 1 GB per session, ~100k–200k files | No |

- Cross-account invokes count against the runtime owner's quotas. — [AgentCore Quotas](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html)

**Runtime pricing**
- microVM (V2) rates. Billing is per second with a 1-second minimum and a 128 MB memory minimum.

  | Architecture | Rate type | vCPU-hour | GB-hour |
  | --- | --- | --- | --- |
  | ARM | Consumption | $0.1276 | $0.0169 |
  | ARM | Committed baseline | $0.0997 | $0.0132 |
  | x86 | Consumption | $0.1505 | $0.0199 |
  | x86 | Committed baseline | $0.1176 | $0.0156 |

  — [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)
- CPU is not charged during I/O wait. Memory stays billable, and V2 reclaims idle memory after 120 s. Managed session storage is free during its preview. — [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)
- Instances cost the EC2 price plus an AgentCore management fee. The page's examples use 12% of the On-Demand price, or 7.8% for G-series instances. — [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)
- The pricing page does not state which Region these rates apply to; its only Region mention is us-east-1, in an example. — [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)

**Memory**
- Quotas — all from [AgentCore Quotas](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html):

  | Quota | Value | Adjustable? |
  | --- | --- | --- |
  | Memory resources per Region | 150 | Yes |
  | Strategies per memory resource | 6 | No |
  | Strategies per account | 900 | — |
  | CreateEvent | 200 TPS per account; 5 TPS per actor per session (conversational) | — |
  | Message size | 100 KB | — |
  | Event size | 10 MB | — |
  | Messages per CreateEvent | 100 | — |
  | Event expiration | 7–365 days | — |
  | RetrieveMemoryRecords | 30 TPS | — |
  | Long-term extraction throughput (built-in strategies) | 150,000 tokens/min | Yes |
  | Episodic extraction per session | 50,000 tokens/min | — |
  | Custom-strategy prompt (AppendToPrompt) | 30 KB | — |

- Pricing — [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/):

  | Item | Price |
  | --- | --- |
  | Short-term ingestion | $1.00/GB (each event billed between 12 KB and 64 KB) |
  | Short-term retrieval | $0.20/GB |
  | Short-term storage | $0.10/GB-month |
  | Long-term storage, built-in strategies | $0.75 per 1,000 records/month |
  | Long-term storage, override/self-managed | $0.25 per 1,000 records/month, plus model cost in your account |
  | Long-term retrieval | $0.50 per 1,000 |

- **Conflict:** short-term event retention was reportedly raised to 10 years on 2026-11-17. The aggregator notes the developer guide still says 365 days while the API reference allows 3,650. The quotas page I fetched still says a maximum of 365. — [timeline](https://hidekazu-konishi.com/entry/aws_history_and_timeline_amazon_bedrock_agentcore.html); [Quotas](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html)

**Gateway**
- Gateway has three target categories:
  - **MCP targets**: aggregated into a single virtual MCP server.
  - **HTTP targets**: passthrough.
  - **Inference targets**: model routing across providers. InvokeModel and model fallback were added 2026-10-22 (via aggregator).

  Different credential providers can be attached per target. — [Gateway targets](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-supported-targets.html); [timeline](https://hidekazu-konishi.com/entry/aws_history_and_timeline_amazon_bedrock_agentcore.html)
- Quotas — all from [AgentCore Quotas](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html):

  | Quota | Value | Adjustable? |
  | --- | --- | --- |
  | Gateways per account | 1,000 | Yes |
  | Targets per gateway | 100 | Yes |
  | Tools per target | 1,000 | Yes |
  | Invocation timeout | 15 min | No |
  | Inline schema | 1 MB | — |
  | S3 schema | 10 MB | — |
  | Tool-call/list rate | 2,000 TPS per gateway and per account | — |
  | Concurrent connections | 10,000 | — |
  | Search-based tool-call rate | 25 per minute | — |
  | Max tool payload | 6 MB | — |

- Pricing: $0.005 per 1,000 API invocations (ListTools/InvokeTool/Ping), $0.025 per 1,000 Search API calls, $0.02 per 100 indexed tools per month, and $0.006/GB for VPC egress data processing. — [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)

**Identity**
- Quotas: 11,000 workload identities, and 50 each of OAuth2, API-key and Payment credential providers (all adjustable). GetResourceOauth2Token and GetWorkloadAccessToken* run at 200 TPS; CompleteResourceTokenAuth at 100 TPS. — [AgentCore Quotas](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html)
- Pricing: $0.010 per 1,000 token or API-key requests for non-AWS resources. There is no charge when Identity is used through Runtime or Gateway. — [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)

**Browser**
- Quotas — all from [AgentCore Quotas](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html):

  | Quota | Value | Adjustable? |
  | --- | --- | --- |
  | Concurrent sessions per account | 1,000 | Yes |
  | Hardware per session | 1 vCPU / 4 GB | No |
  | Automation streams per session | 1 | — |
  | Live-view streams per session | 1 | — |
  | Async command duration | 8 h | — |
  | Disk | 10 GB | — |
  | Extensions | up to 10 per session, 10 MB each | — |
  | Profiles | 50 MB each (cookies + localStorage), 100 per account | — |
  | Proxies | up to 5 per session | — |

- Pricing: $0.0895 per vCPU-hour and $0.00945 per GB-hour (peak memory per second). Per-second billing; idle/I/O wait is free if no background process runs. Browser Profiles are billed at S3 Standard rates from 2026-04-15. — [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)

**Code Interpreter**
- Quotas: 1,000 concurrent sessions (adjustable), 2 vCPU / 8 GB per session, 15-minute synchronous request, 100 MB payload, 8-hour async commands, 10 GB disk, 30 TPS for each API. — [AgentCore Quotas](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html)
- Pricing: same rates as Browser. — [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)

**Observability**
- Billed at standard CloudWatch rates for spans, logs and metrics; there is no AgentCore-specific charge. CloudWatch generative AI observability went GA on 2025-10-13. — [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/); [timeline citing What's New](https://hidekazu-konishi.com/entry/aws_history_and_timeline_amazon_bedrock_agentcore.html)

**Policy**
- Quotas (none adjustable) — all from [AgentCore Quotas](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html):

  | Quota | Value |
  | --- | --- |
  | Policy engines per Region | 1,000 |
  | Policies per engine | 1,000 |
  | Size per policy | 10 KB |
  | Total policy size per resource | 200 KB |
  | Cedar schema per engine | 400 KB (generated from all tools on all associated gateways; grows with tool count and parameter complexity) |
  | Temporal policies per engine | 20 |
  | Temporal operators per policy | 3 |
  | Temporal look-back window | 24 h |

- Pricing: $0.025 per 1,000 authorization requests, with the first 100 temporal policies per engine free of authorization charges. Natural-language authoring is listed as $0.13 per 1,000 input tokens in the table, but the body text says "per one million". **This conflicts on AWS's own page; verify.** Guardrail usage is billed under Bedrock. — [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)

**Evaluations**
- Quotas — all from [AgentCore Quotas](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html):

  | Quota | Value |
  | --- | --- |
  | Built-in evaluator input tokens | 1M per minute (adjustable) |
  | Built-in evaluations | 1,200 per minute (200 in Mumbai and Singapore) |
  | Evaluators per on-demand call | 1 |
  | Spans per session | 20,000 |
  | Input tokens per evaluation | 200,000 |
  | Online eval configurations | 1,000 |
  | Evaluators per online configuration | 25 |
  | Custom evaluators | 10,000 |
  | Batch: active jobs | 5 |
  | Batch: sessions per job | 500 |
  | Batch: evaluators per job | 10 |

- Pricing:
  - Orchestration: $0.50 per 1,000 tasks (one task = one evaluator on one job).
  - Built-in judge model: $0.20 per 1M input tokens and $1.00 per 1M output tokens.
  - Custom evaluators on your own model or Lambda pay orchestration only.
  - Failed or retried evaluations are not charged.

  — [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)

**Free tier**
- New AWS customers get up to $200 in Free Tier credits. — [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)

### Inferences
- The 8-hour session cap and 15-minute synchronous timeout on microVM Runtime mean longer jobs must use async/background tasks (up to 8 hours) or the Instances compute type (up to 14 days). Durable context must go to Memory, not the session filesystem.
- The new-session creation rate (25 TPS default) is more likely to bind a bursty consumer-facing agent than the 1,000 TPS data-plane limit. Request an increase early.
- The 6-strategies-per-memory cap and the 150 memory resources per Region shape multi-tenant designs. The docs favor one memory resource with actor/session namespacing over one memory per tenant.
- Policy's 400 KB Cedar schema cap scales with total tools across all gateways tied to one policy engine. Very large tool catalogs may need several engines.

### Gaps
- I did not retrieve the names of the 13 built-in evaluators; the built-in evaluators page did not list them in the fetched content.
- The pricing page doesn't confirm whether the listed rates are us-east-1 only or apply in every Region.
- I did not personally open the primary What's New posts for several 2026 dates (Policy GA, V2 default, Instances GA, harness GA). Those dates come from an aggregator that links them.
- Bedrock Guardrails per-guardrail quotas could not be fetched (see Q3).

---

## Q2. AWS-documented best practices per AgentCore service

### Takeaway
AWS's guidance converges on a few rules:
- Use one Runtime session ID per user conversation, and treat sessions as isolated, ephemeral microVMs.
- Keep credentials out of agent code: use Identity's token vault and the `@requires_access_token` decorator, with session-bound callback URLs for 3-legged OAuth (3LO).
- Front tools with Gateway, and enforce deterministic, Cedar-based Policy at the Gateway boundary rather than inside the agent.
- Use Memory strategies (built-in, override or self-managed) for long-term context.
- Instrument with OpenTelemetry so Observability and Evaluations work.
- Web Bot Auth *reduces* CAPTCHAs only on sites behind participating bot-control vendors. It does not solve CAPTCHAs.

### Cited Findings

**Runtime**
- Generate a unique session ID per user conversation and reuse it for follow-ups. Session state is ephemeral, so use AgentCore Memory for durable context. A request with the same session ID after termination gets a fresh microVM. — [Runtime how it works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html)
- Framework-agnostic: the SDK supports LangGraph, CrewAI and Strands. The Agents Classic migration doc also lists LangChain, OpenAI Agents SDK, Claude Agent SDK and custom code as supported on AgentCore. SDKs exist for Python, TypeScript and Rust. — [Runtime how it works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html); [Agents Classic maintenance mode](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html)
- On V2:
  - Report healthy on `/ping` as soon as the server can accept requests.
  - Put heavy initialization in the build warmup hook so the snapshot captures an initialized agent.
  - Poll `get_agent_runtime` until READY; calling update or delete before then returns ConflictException.
  - Start with consumption pricing and watch the `CPUUsed-vCPUHours` and `MemoryUsed-GBHours` metrics before choosing a committed baseline.
  - Re-send `resourceConfigurations` on every update, or the runtime falls back to consumption pricing.

  — [Runtime how it works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html)
- Inbound auth is either IAM SigV4 or OAuth 2.0/OIDC: a discovery URL plus allowed audiences and allowed clients, for IdPs such as Cognito, Okta or Entra ID. Outbound auth (OAuth or API keys, user-delegated or autonomous) goes through AgentCore Identity "preventing credential exposure in your agent code or logs". — [Runtime how it works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html)
- Use endpoints (aliases) such as dev/test/prod that point to immutable versions, so rollouts and rollbacks need no downtime. — [Runtime how it works](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html)

**Identity**
- Two outbound flows: `auth_flow="USER_FEDERATION"` (3LO, e.g. Google Drive on behalf of a user) and `"M2M"` (2-legged). Tokens are stored in the AgentCore Identity token vault and retrieved by authorized agents. Set `callback_url` for session binding. — [Obtain OAuth 2.0 access token](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/identity-authentication.html)
- Refresh tokens are stored and used automatically, so users reconsent less often. Some providers need configuration first:

  | Provider | Required setting |
  | --- | --- |
  | Google | `access_type=offline` in `customParameters` |
  | Microsoft | `offline_access` scope |
  | Salesforce | `refresh_token` scope |
  | Atlassian | `offline_access` scope |
  | GitHub, Slack | Enable token expiration/rotation in the app settings |

  — [Obtain OAuth 2.0 access token](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/identity-authentication.html)
- Caveat: "Access tokens returned by AgentCore are not guaranteed to be valid". Revocation on the provider side cannot be detected, so use `forceAuthentication: true` to re-run the flow. — [Obtain OAuth 2.0 access token](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/identity-authentication.html)
- In production, stream the 3LO authorization URL back to the calling app (streaming, callback or polling patterns) instead of printing it. Use RFC 8707 resource indicators (via Cognito) to scope token audience, which is particularly relevant for MCP. — [Obtain OAuth 2.0 access token](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/identity-authentication.html)
- 2026 additions (via aggregator):
  - On-Behalf-Of token exchange (2026-04-30)
  - Bring your own secrets from Secrets Manager (2026-06-01)
  - Managed consent portal (2026-09-01)
  - Agent/workload identities ("IAM for agents"), in preview in 2026-12

  — [timeline](https://hidekazu-konishi.com/entry/aws_history_and_timeline_amazon_bedrock_agentcore.html)

**Gateway**
- Gateway aggregates MCP targets into a single virtual MCP server, passes HTTP targets through, and routes inference targets across model providers. Attach a credential provider per target for least-privilege outbound access. — [Gateway targets](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-supported-targets.html)
- AWS's Agents Classic migration guidance maps old "action groups" (OpenAPI or Lambda) to "Tools exposed through AgentCore gateway as MCP tools wrapping REST APIs and Lambda functions". Knowledge Bases are integrated through Gateway. — [Agents Classic maintenance mode](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html)

**Policy**
- Policy intercepts all agent traffic through Gateway and evaluates each request against Cedar policies before allowing tool access. Policies can use principal identity and tool input parameters. Enforcement happens "at the boundary outside of agent's code", reducing "the risk of policy bypass through agent manipulation". Every decision is logged to CloudWatch. — [Policy overview](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy.html)
- Natural-language authoring generates candidate Cedar, validates it against the tool schema, and uses automated reasoning to flag overly permissive, overly restrictive or unsatisfiable policies before enforcement. — [Policy overview](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy.html)
- Policies can also be written in the open-source Dogwood language, which supports:
  - temporal conditions: an approval must happen before a transfer, count limits, running budget totals;
  - provider signals: e.g. Guardrails content-safety or prompt-attack scores, consulted at evaluation time.

  Temporal policies arrived 2026-08-06. Bedrock Guardrails in Policy arrived 2026-06-17 (initially us-east-1, eu-west-2, eu-north-1, ap-southeast-2 and ap-northeast-1). Third-party guardrails arrived 2026-12-01 (via aggregator). — [Policy overview](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy.html); [What's New, Policy + Guardrails](https://aws.amazon.com/about-aws/whats-new/2026/06/amazon-bedrock-agentcore-policy-guardrails-generally-available); [timeline](https://hidekazu-konishi.com/entry/aws_history_and_timeline_amazon_bedrock_agentcore.html)
- Guardrails in Policy check the inputs to every gateway target call (tools, agents, models) and the outputs of authorized actions, at the gateway, "outside the agent's code". — [What's New, Policy + Guardrails](https://aws.amazon.com/about-aws/whats-new/2026/06/amazon-bedrock-agentcore-policy-guardrails-generally-available)

**Memory**
- Without strategies, no long-term records are extracted. The three strategy types:

  | Type | What you control | Storage price |
  | --- | --- | --- |
  | Built-in | Nothing beyond basic triggers; AgentCore runs benchmarked extraction | Highest |
  | Built-in override | Custom prompts on the AgentCore pipeline, using Bedrock models in your account | Lower |
  | Self-managed | The whole pipeline, with any model or prompts | Lower |

  One memory resource can mix built-in and custom strategies. — [Memory strategies](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory-strategies.html)
- An episodic memory strategy was added 2025-12-02. 2026 additions include long-term memory metadata, cross-account access, flexible namespaces with fine-grained access control (2026-08-28), and configurable long-term TTL (2026-10-13). — [timeline](https://hidekazu-konishi.com/entry/aws_history_and_timeline_amazon_bedrock_agentcore.html)
- Migration docs: pass `--actor-id` to scope memory per user; "Each actor gets isolated memory. Long-term strategies scope extracted knowledge by actor ID." — [Agents Classic maintenance mode](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html)

**Browser and CAPTCHAs**
- Web Bot Auth is in **Preview** and based on a draft IETF protocol. It signs each HTTP request with `Signature`, `Signature-Agent` and `Signature-Input` headers. Supported vendors: Cloudflare, HUMAN Security, Akamai, DataDome and F5. It is off by default and is enabled with `browserSigning: {enabled: true}` at browser creation, using an execution role with a trust policy. — [Web Bot Auth](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/browser-web-bot-auth.html)
- Limitations (AWS's words): it *reduces* CAPTCHAs and does not solve them. "Not all websites will recognize or allow signed agent traffic", site owners "may block, monitor, or rate-limit agent traffic regardless of cryptographic signatures", and sites using other anti-bot vendors "may still present challenges." — [Web Bot Auth](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/browser-web-bot-auth.html)
- Each Browser session allows 1 live-view stream and 1 automation stream. — [AgentCore Quotas](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html)
- 2026 additions: custom Chrome extensions (Jan), browser profiles for persisting cookies/localStorage (Feb), proxy configuration (Feb), Chrome enterprise policies and custom root CA (Mar), OS-level interactions (Apr). — [timeline](https://hidekazu-konishi.com/entry/aws_history_and_timeline_amazon_bedrock_agentcore.html)

**Evaluations and Observability**
- Evaluations integrates with Strands and LangGraph through OpenTelemetry/OpenInference instrumentation. Traces are converted to a unified format and scored by an LLM judge. Built-in evaluators are referenced as `Builtin.<Name>` (e.g. `Builtin.Helpfulness`), and their models and prompt templates cannot be modified. — [Evaluations](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/evaluations.html); [Built-in evaluators](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/built-in-evaluators-overview.html)
- Evaluation modes: online (samples live traces), on-demand (CI/CD regression), batch, dataset evaluation, dataset generation and simulation. Batch evaluation, recommendations and A/B testing went GA on 2026-06-17 (via aggregator). — [Evaluations](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/evaluations.html); [timeline](https://hidekazu-konishi.com/entry/aws_history_and_timeline_amazon_bedrock_agentcore.html)
- Since 2026-07-23, Observability writes traces and logs to one log group (via aggregator). — [timeline](https://hidekazu-konishi.com/entry/aws_history_and_timeline_amazon_bedrock_agentcore.html)

### Inferences
- For a planned architecture that does 3LO to Google, the documented pattern is:
  - an OAuth2 credential provider for Google, with `access_type=offline` to get refresh tokens;
  - `@requires_access_token(auth_flow="USER_FEDERATION", callback_url=...)` inside the Runtime agent;
  - the auth URL streamed back to the client UI;
  - `forceAuthentication` as the recovery path when a token has been revoked.
- If a design assumes AgentCore Browser will get past CAPTCHAs, that is not supported. AWS describes Web Bot Auth (still in preview) only as reducing challenges on cooperating vendors' sites.
- Policy is enforced only for traffic routed through Gateway. Tools called directly from agent code bypass it. To make the guarantee hold, all side-effecting tools should go through Gateway.

### Gaps
- I did not retrieve AWS docs on Browser session recording to S3 or detailed live-view usage, beyond the stream quotas.
- I did not fetch AWS's documented Observability setup (ADOT, the `aws-opentelemetry-distro` package, enabling CloudWatch Transaction Search).
- I did not retrieve the Policy enforcement-mode names (e.g. log-only vs enforce) or the default-deny semantics.

---

## Q3. Amazon Bedrock Guardrails: policies, contextual grounding, ApplyGuardrail, best practices and limitations

### Takeaway
Guardrails has seven policy types:
- content filters, including image content and prompt attack
- denied topics
- word filters
- sensitive information (PII and regex)
- contextual grounding (grounding and relevance)
- automated reasoning checks

Each can be applied inline with Converse/Invoke or standalone through ApplyGuardrail, which works with any model or agent. Contextual grounding has hard size caps (100,000-character source, 1,000-character query, 5,000-character response) and scores responses from 0 to 0.99. Automated Reasoning is detect-only: it doesn't block content, doesn't stream, and supports English only. Pricing runs $0.10–$0.17 per 1,000 text units (1,000 characters each) depending on policy; word filters and regex are free.

### Cited Findings

**Policy types**
- Content filters cover text and images for Hate, Insults, Sexual, Violence and Misconduct, plus Prompt Attack (jailbreak, injection, and prompt leakage on Standard tier only). They do not cover reasoning content. Standard tier extends detection into code elements: comments, identifiers and string literals. — [Guardrail components](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-components.html)
- The other policy types are denied topics, word filters (exact match plus a managed profanity list), sensitive information filters (ML-based, context-dependent PII detection with block or mask, plus custom regex), contextual grounding, and Automated Reasoning checks. — [Guardrail components](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-components.html)
- Caveat: content blocked by any policy appears as plain text in Bedrock model invocation logs if those logs are enabled. — [Guardrail components](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-components.html)

**Contextual grounding check** — all from [Contextual grounding check](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-contextual-grounding-check.html)
- It produces a grounding score (is the response supported by the source; new information counts as ungrounded) and a relevance score (does it answer the query).
- Thresholds run from 0 to 0.99; 1 is invalid. A response scoring below the threshold is blocked (action BLOCK) or only flagged (action NONE).
- AWS suggests 0.7 as a starting point for conversational and reasoning use cases on Standard tier.
- Size limits: grounding source up to 100,000 characters, query up to 1,000 characters, response up to 5,000 characters.
- Multiple `grounding_source` blocks are concatenated and evaluated together, and so are multiple `query` blocks.
- Supported use cases are summarization, paraphrasing and QA.
  - Classic tier is strict (reasonable inferences lower the score) and does not support conversational use. It supports English, French and Spanish.
  - Standard tier supports conversational and reasoning responses, gives more consistent scores and covers more languages. It requires cross-Region inference and is available only in a subset of Regions.
  - If you omit `tierConfig`, the guardrail uses Classic.
- Gotchas:
  - `UpdateGuardrail` replaces the whole configuration. Omitting `tierConfig` silently resets the tier to Classic.
  - Relevance is checked per chunk; if any chunk is relevant, the whole response counts as relevant. In streaming, an irrelevant response can be fully streamed to the user before it is flagged.
- The check runs only on output (it needs a model response), never on the prompt.

**ApplyGuardrail (standalone)**
- Mark content blocks with qualifiers:
  - `grounding_source` and `query` are used only by the grounding check and are excluded from the other policies.
  - A block with no qualifier, or with `guard_content`, is the content to guard and is evaluated by all policies.
  - Combine qualifiers, e.g. `["grounding_source","guard_content"]`, to have a block serve as grounding reference and also be checked by the other policies.
  - At least one block must be unqualified or `guard_content` for the non-grounding policies to run.

  — [Contextual grounding check](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-contextual-grounding-check.html)
- Request fields: guardrailIdentifier, guardrailVersion, `source` = INPUT (user prompt) or OUTPUT (model response), and the `content` blocks. The response carries:
  - `action`: GUARDRAIL_INTERVENED or NONE;
  - `outputs`: masked text, the canned block message, or empty if no action;
  - `assessments` per policy;
  - `usage` in units per policy;
  - `guardrailCoverage` (characters guarded vs total) and `guardrailProcessingLatency`.

  `outputScope: FULL` also returns non-detected entries for debugging; this does not apply to word filters or regex. — [Use ApplyGuardrail](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-use-independent-api.html)
- ApplyGuardrail is "decoupled from foundation models". It can check input before RAG retrieval, check outputs from any model, and be placed anywhere in the application flow. — [Use ApplyGuardrail](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-use-independent-api.html)

**Automated Reasoning checks** — all from [Automated Reasoning checks](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-automated-reasoning-checks.html)
- They use formal logic to validate responses against a policy extracted from your source documents. They:
  - detect incorrect statements;
  - flag unstated assumptions;
  - give verifiable explanations.

  They operate in **detect mode only**; they never block.
- Limitations:
  - No prompt-injection protection.
  - Encoded text (Base64, hex, percent-encoding) may cause the whole submission not to be evaluated.
  - No off-topic detection.
  - No streaming.
  - English (US) only.
  - A VALID result covers only statements captured by policy variables.
  - Source documents are limited to 5 MB / 50,000 characters.
  - Latency grows with the number of variables.
  - Non-linear arithmetic can return TOO_COMPLEX.
- GA Regions: us-east-1, us-west-2, us-east-2, eu-central-1, eu-west-3, eu-west-1 and ap-southeast-2. Processing uses cross-Region inference within the US, EU or Australia geography.
- Every validation request is charged, whatever the result.

**Guardrails pricing**
- Rates per 1,000 text units (a text unit is up to 1,000 characters):

  | Policy | Price |
  | --- | --- |
  | Content filters (text) | $0.15 |
  | Content filters (image) | $0.00075 per image |
  | Denied topics | $0.15 |
  | PII filters | $0.10 |
  | Regex filters | Free |
  | Word filters | Free |
  | Contextual grounding | $0.10 (source + query + response characters counted together) |
  | Automated Reasoning | $0.17 per policy |

  Standard and Classic tiers are priced the same. A separate InvokeGuardrailChecks API has lower rates: $0.07 for content filters and $0.08 for the prompt-attack filter. — [Bedrock pricing](https://aws.amazon.com/bedrock/pricing/)

**Guardrails quotas**
- In Feb 2025 the ApplyGuardrail on-demand rate quota rose to 50 requests per second, from 25. Per-policy text-units-per-second quotas also exist. Values vary by Region; one source reports Tokyo unchanged at 25. — [What's New Feb 2025](https://aws.amazon.com/about-aws/whats-new/2025/02/amazon-bedrock-guardrails-increase-service-quota-limits); [Classmethod (JP)](https://dev.classmethod.jp/articles/amazon-bedrock-guardrails-increase-applyguardrails-api-quota-limits)

**Guardrails and agents**
- Guardrails configured on a Bedrock model still apply when that model is invoked through AgentCore. Agent-level guardrail enforcement is done through AgentCore Gateway policies. — [Agents Classic maintenance mode](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html)

### Inferences
- For a RAG or agent answer longer than 5,000 characters, the response must be split into chunks for grounding checks, or the check can't be used directly. Sources over 100,000 characters must be trimmed to the retrieved passages.
- Use Standard tier with cross-Region inference for chat-style agents. Classic penalizes conversational phrasing.
- Automated Reasoning should be paired with content filters (for prompt attack) and denied topics (for off-topic), since on its own it neither blocks nor detects injection.
- Teams that log invocations should note that blocked content appears in plain text in invocation logs, which matters for PII handling.

### Gaps
- I could not retrieve the current Guardrails per-resource quota table (denied topics per guardrail, words per word filter, regex count, guardrails per account): the `guardrails-limits` page returned no content. Verify these in the Service Quotas console or the Bedrock General Reference.
- I did not verify the current per-Region ApplyGuardrail TPS or text-units-per-second values beyond the Feb 2025 announcement.
- Standard-tier Region list: not retrieved.

---

## Q4. How AgentCore relates to Bedrock Agents (now "Agents Classic") and to the Strands Agents SDK; when AWS recommends which

### Takeaway
As of 2026, Bedrock Agents has been renamed **Bedrock Agents Classic**. It closed to new customers on 2026-07-30 and is in maintenance mode: no new features and a frozen model catalog, but no end-of-life date. AWS recommends AgentCore for all new agent work. The managed **harness** (config-based, closest to Agents Classic) is the default path. Code-defined agents on AgentCore Runtime, using any framework (Strands, LangChain/LangGraph, CrewAI, OpenAI Agents SDK, Claude Agent SDK or custom), are for when you need to own the agent loop. Strands is one framework that runs on AgentCore, not an alternative to it.

### Cited Findings
- Bedrock Agents (launched Nov 2023) is now Agents Classic and "will no longer be open to new customers starting on July 30, 2026". Its model catalog is frozen as of that date. Accounts with Agents activity in the past 12 months are allowlisted; other accounts get AccessDeniedException (403) on CreateAgent and InvokeInlineAgent. There is "no planned end-of-life date" and no exception process. — [Agents Classic maintenance mode](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html)
- Recommendation: "Use the harness unless you have a specific reason to own the loop yourself", e.g. an existing agent codebase to migrate or orchestration the harness can't yet express. Code-defined agents support any framework: Strands, LangChain, OpenAI Agents SDK, Claude Agent SDK or custom. — [Agents Classic maintenance mode](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html)
- Gaps in harness parity with Agents Classic:
  - Stage-specific prompt overrides are "not directly replicated".
  - Multi-agent routing mode is "not straightforward today"; only supervisor via agent-as-tool is supported.
  - Custom orchestrators require Runtime, not harness.

  — [Agents Classic maintenance mode](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html)
- There is no separate charge for harness orchestration. AgentCore supports the full Bedrock model catalog plus OpenAI, Gemini and any OpenAI-compatible endpoint. — [Agents Classic maintenance mode](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html)
- Migration tooling: the `amazon-bedrock` skill in the agent toolkit for AWS, and AgentCore CLI import of Agents Classic configurations. — [Agents Classic maintenance mode](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html)
- Harness went to preview on 2026-04-22 and GA on 2026-06-17. The maintenance-mode announcement was 2026-06-30. A "Strands Box" preview for Runtime appeared on 2026-12-01. (All via aggregator.) — [timeline](https://hidekazu-konishi.com/entry/aws_history_and_timeline_amazon_bedrock_agentcore.html)

### Inferences
- Any planned architecture that starts new work on Bedrock Agents (Classic) in a fresh account will fail outright: CreateAgent returns 403. New designs should target AgentCore harness or Runtime.
- Using the Claude Agent SDK or Strands on AgentCore Runtime matches AWS's documented "code-defined agents" path.

### Gaps
- I did not find a 2026 AWS statement that prescribes Strands over other frameworks. AWS docs consistently present AgentCore as framework-agnostic.
- I did not research the details of "Strands Box" (2026-12-01 preview).

---

## Q5. re:Invent 2025 announcements and 2026 updates

### Takeaway
re:Invent 2025 (2025-12-02) brought Policy (preview), Evaluations (preview), episodic memory, and Runtime bidirectional streaming. 2026 was a large expansion year:
- Policy GA (Mar), with guardrails added in June and temporal policies in August
- Evaluations GA (Mar), plus optimization (batch eval, A/B tests, recommendations) GA in June
- managed harness GA (Jun)
- Agents Classic maintenance mode (Jun/Jul)
- Runtime Instances GA (Aug)
- Runtime V2 (Sep), the default from Nov
- Web Search GA (Jun)
- Payments GA (Aug)
- Agent Registry GA (Aug)
- re:Invent 2026 week (Dec 1): third-party guardrails in Policy, Agent Registry fleet view, Strands Box preview, cost visibility preview

### Cited Findings
- 2025-12-02: Policy (preview), Evaluations (preview) and the episodic memory strategy; Runtime bidirectional streaming. — [What's New](https://aws.amazon.com/about-aws/whats-new/2025/12/amazon-bedrock-agentcore-policy-evaluations-preview); [timeline](https://hidekazu-konishi.com/entry/aws_history_and_timeline_amazon_bedrock_agentcore.html)
- 2026-03-31: Evaluations GA. — [What's New](https://aws.amazon.com/about-aws/whats-new/2026/03/agentcore-evaluations-generally-available)
- 2026-06-17: Policy gains Bedrock Guardrails support. — [What's New](https://aws.amazon.com/about-aws/whats-new/2026/06/amazon-bedrock-agentcore-policy-guardrails-generally-available)
- 2026-07-30: Agents Classic closes to new customers. — [Agents Classic maintenance mode](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html)
- Via aggregator (each row links a primary What's New post) — [timeline](https://hidekazu-konishi.com/entry/aws_history_and_timeline_amazon_bedrock_agentcore.html):

  | Date | Announcement |
  | --- | --- |
  | 2025-10-30 | Web Bot Auth preview |
  | 2025-11-04 | Direct code deployment |
  | 2026-03-03 | Policy GA |
  | 2026-03-17 | Runtime shell commands |
  | 2026-03-25 | Managed session storage preview |
  | 2026-04-09 | Agent Registry preview |
  | 2026-05-07 | Payments preview |
  | 2026-06-16 | Web Search GA |
  | 2026-06-17 | Harness GA |
  | 2026-07-01 | Default Runtime concurrent-session quota raised |
  | 2026-08-06 | Runtime Instances GA; temporal policies and Gateway rate limiting |
  | 2026-08-18 | Payments GA |
  | 2026-08-31 | Agent Registry GA |
  | 2026-09-18 | Runtime V2 |
  | 2026-10-22 | Gateway InvokeModel and model fallback |
  | 2026-10-28 | CLI 1.0 |
  | 2026-11-12 | V2 becomes the default |
  | 2026-11-17 | Memory 10-year retention |
  | 2026-11-29 | V2 x86_64 support |
  | 2026-12-01 | Third-party guardrails in Policy; Strands Box preview; cost visibility preview |
  | 2026-12 | Agent/workload identities preview (release notes only) |

### Inferences
- Architectures designed against mid-2025 AgentCore docs are likely out of date in several places:
  - the V1 2 GB image limit;
  - the absence of Instances, so no runs beyond 8 hours;
  - Policy and Evaluations treated as preview;
  - no harness;
  - Bedrock Agents treated as a viable new-build option.

### Gaps
- I could not confirm which 2026-12-01 announcements were made on the re:Invent 2026 stage versus ordinary What's New posts.
- I did not verify any 2026 Guardrails-specific launches (e.g. new filter types) beyond Standard tier, code domain support and the InvokeGuardrailChecks pricing found on the pricing page. No dated Guardrails 2026 announcement was found in this session.
