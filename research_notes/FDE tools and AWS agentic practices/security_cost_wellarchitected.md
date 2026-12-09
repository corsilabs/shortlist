# Security, Governance, Cost Control and Well-Architected Guidance for Agentic AI on AWS (2025-2026)

Research date: 2026-12-09. Reference workload throughout: a personal job-application agent on AWS that handles PII and third-party OAuth tokens (Gmail and Google Calendar), using Bedrock Claude, AgentCore Browser and Identity, Step Functions, Lambda, Aurora Postgres, S3, SES inbound and CDK.

## Q1. AWS Well-Architected lenses for GenAI and agentic AI: pillars and key best practices

### Takeaway
As of December 2026 AWS has three relevant lenses. The **Generative AI Lens** launched in April 2025 and was updated on 19 November 2025 with an agentic preamble. The **Responsible AI Lens** launched in November 2025. The standalone **Agentic AI Lens**, published 10 June 2026, is the most specific benchmark for this architecture. It uses question IDs AGENTSEC, AGENTCOST, AGENTOPS, AGENTREL, AGENTPERF and AGENTSUS. Its "first agent" path is AGENTOPS01, AGENTREL02, AGENTSEC03 and AGENTSEC08. Its "production" path adds AGENTOPS05 and 06, AGENTPERF02, and AGENTCOST01 and 02.

### Cited Findings
**Agentic AI Lens (published 2026-06-10)**
- It is organized around the six Well-Architected pillars and covers AgentCore Runtime, Gateway (MCP), Memory, Identity, Observability, Evaluations and Policy ("Cedar-based access control"), plus Strands Agents, MCP and A2A. It ships as a custom lens JSON that can be imported into the AWS WA Tool. — [Agentic AI Lens](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentic-ai-lens.md)
- Responsible-AI principles are built into the lens:
  - "Bounded autonomy" (AGENTSEC04)
  - Logged, traced and auditable decisions (AGENTOPS05)
  - Tiered human oversight "match[ing] the level of human review to the risk and reversibility of each agent action" (AGENTREL02-BP05)
  - Goal-alignment evaluation (AGENTOPS06)
  — [Agentic AI Lens](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentic-ai-lens.md)
- Roadmap reading paths:
  - **First agent:** AGENTOPS01 (roles, success criteria, handoff), AGENTREL02 (atomic tasks, least privilege, clear instructions), AGENTSEC03 (identity, least privilege, strong authentication), AGENTSEC08 (validate inputs, filter outputs).
  - **Production:** AGENTOPS05 (tracing, anomaly detection, dashboards), AGENTOPS06 (evaluation with LLM-as-judge), AGENTPERF02, AGENTCOST01 and 02.
  - **Hardening:** AGENTSEC04 (guardrails and human-in-the-loop), AGENTSEC07 (protect human oversight, detect rogue agents), AGENTREL06 (legacy integration with fallbacks and idempotency).
  — [Agentic AI Lens](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentic-ai-lens.md)
- Security pillar capabilities AGENTSEC01–09:
  - 01: Secure agent memory and state
  - 02: Secure agent tool usage
  - 03: Agent identity and permission management
  - 04: Goal alignment and manipulation prevention
  - 05: Observability and non-repudiation
  - 06: Secure multi-agent orchestration
  - 07: Human oversight protection and agent containment
  - 08: Secure agent inputs and outputs
  - 09: Vulnerability scanning and penetration testing
  — [Agentic AI Lens – Security](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/security.html)
- Cost pillar capabilities AGENTCOST01–07:
  - 01: Reasoning and execution
  - 02: Model invocation and tokens
  - 03: Memory and state
  - 04: Tool serving
  - 05: Cost visibility and attribution
  - 06: Discovery and deployment
  - 07: Cost governance and continuous optimization
  — [Agentic AI Lens – Cost optimization](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/cost-optimization.html)

**Generative AI Lens (launched 2025-04-17; current version dated 2025-11-19)**
- The November 2025 update added an agentic AI preamble, an updated data architecture preamble and new best practices. It was announced alongside the new Responsible AI Lens and an updated ML Lens on 18 November 2025 (re:Invent 2025). — [AWS What's New, Nov 2025](https://aws.amazon.com/about-aws/whats-new/2025/11/new-aws-well-architected-lenses-ai-ml-workloads); [AWS Architecture Blog](https://aws.amazon.com/blogs/architecture/architecting-for-ai-excellence-aws-launches-three-well-architected-lenses-at-reinvent-2025)
- The lens covers Bedrock and SageMaker AI and points to the ML Lens for traditional ML. Its pillar focus areas include:
  - **Security:** "protect generative AI endpoints, mitigate risks of harmful outputs and excessive agency, monitor and audit events, secure prompts and remediate model poisoning risks."
  - **Cost:** "select cost-optimized models, balance cost and performance of inference, engineer prompts for cost, optimize vector stores and agent workflows."
  — [Generative AI Lens](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/generative-ai-lens.html)
- Security questions GENSEC01–06: Endpoint security, Response validation, Event monitoring, Prompt security, Excessive agency, Data poisoning. The four security principles are comprehensive access controls, secure data and communication flows (private networking, input sanitization, secured prompt catalogs), monitoring and enforcing security boundaries, and controlling AI system behaviors. — [GenAI Lens – Security](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/security.html)
- GENSEC05 ("How do you avoid excessive agency for models?") ties directly to the OWASP LLM Top 10. Its single best practice is GENSEC05-BP01: "Implement least privilege access and permissions boundaries for agentic workflows". — [GENSEC05](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/gensec05.html)
- Cost questions GENCOST01–05: Model selection, Pricing model, Cost-aware prompting, Cost-informed vector stores, Cost-informed agents. Its principles include "Design workflow boundaries: Establish clear limits and exit conditions … stopping conditions". — [GenAI Lens – Cost](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/cost-optimization.html)

### Inferences
- For a portfolio review, the Agentic AI Lens (June 2026) is the most current and specific checklist. Cite AGENTSEC03, 02, 08, 04 and 07 and AGENTCOST01, 02 and 05 by ID, then use GENSEC05 and GENCOST05 as the GenAI-Lens cross-references.
- A personal job-application agent that sends email or calendar invites is a "mutating action" agent. Tiered HITL (AGENTREL02-BP05) is the lens-endorsed pattern. Step Functions `waitForTaskToken` approval steps fit naturally here.

### Gaps
- I did not read individual best-practice pages beyond AGENTSEC02, 03 and 08 and AGENTCOST01 and 02. The implementation details for AGENTSEC01 (memory), 05 (non-repudiation) and 07 are not captured here.
- I did not fetch the Machine Learning Lens update (November 2025). It matters little here because the workload does no training.
- I did not open the Responsible AI Lens content. Only its launch (November 2025) is confirmed.

## Q2. AWS security frameworks for agents, cross-referenced to OWASP and MITRE ATLAS

### Takeaway
AWS's **Agentic AI Security Scoping Matrix** classifies agents into four scopes by agency and autonomy, across six security dimensions. It extends the older (2023–24) Generative AI Security Scoping Matrix. The job-application agent most likely sits in **Scope 2 (Prescribed Agency, HITL approval before execution)** or **Scope 3 (Supervised Agency)**.

AWS Prescriptive Guidance "Security for agentic AI on AWS" gives eight categories of best practices mapped to the OWASP LLM Top 10 (2025). OWASP's separate **Top 10 for Agentic Applications (ASI01–ASI10, published 2025-12-09)** is the agent-specific threat list to cross-reference. MITRE ATLAS added agent-specific techniques in late 2025 and 2026.

### Cited Findings
**Agentic AI Security Scoping Matrix (AWS)**
- The four scopes:
  - **Scope 1 – No Agency:** read-only, predefined paths, human-initiated.
  - **Scope 2 – Prescribed Agency:** agents "propose and prepare changes but cannot execute them" and need mandatory HITL approval. Key controls are approval workflows and secure agent-to-human channels.
  - **Scope 3 – Supervised Agency:** multi-step tasks within bounded parameters, with no per-action approval once activated. Key controls are continuous monitoring, behavioral validation and "effective shut-off switches".
  - **Scope 4 – Full Agency:** self-initiating. Key controls are advanced behavioral monitoring, anomaly detection and automated containment.
  — [AWS Agentic AI Scoping Matrix](https://aws.amazon.com/ai/security/agentic-ai-scoping-matrix/)
- The six dimensions:
  1. **Identity Context:** higher scopes add identity delegation, continuous verification, agent attestation, just-in-time credentials and confused-deputy protection.
  2. **Data, Memory & State Protection:** encrypted state and memory-poisoning protection.
  3. **Audit & Logging:** at higher scopes, "tamper-evident logs that capture reasoning".
  4. **Agent & LLM Controls:** guardrails, I/O validation, sandboxing, resource quotas and circuit breakers.
  5. **Agency Perimeters & Policies.**
  6. **Orchestration:** rollback and compensation.
  — [AWS Agentic AI Scoping Matrix](https://aws.amazon.com/ai/security/agentic-ai-scoping-matrix/)
- The matrix was announced on the AWS Security Blog ("The Agentic AI Security Scoping Matrix: A framework for securing autonomous AI systems"). — [AWS Security Blog](https://aws.amazon.com/blogs/security/the-agentic-ai-security-scoping-matrix-a-framework-for-securing-autonomous-ai-systems). A Cloud Security Alliance commentary dated 2025-12-16 proposes a 3x3 variant that separates data operations from autonomy. — [CSA](https://cloudsecurityalliance.org/blog/2025/12/16/enhancing-the-agentic-ai-security-scoping-matrix-a-multi-dimensional-approach)

**AWS Prescriptive Guidance: "Security for agentic AI on AWS" (James Schafer, Melanie Li)**
- The guide maps its best practices to the OWASP Top 10 for LLM Applications. It labels each recommendation "AI-specific" or "General" and advises multiple controls across more than one control type for each threat. — [Prescriptive Guidance intro](https://docs.aws.amazon.com/prescriptive-guidance/latest/agentic-ai-security/introduction.html)
- Its eight categories: (1) system design, (2) secure development, (3) security evaluation suites, (4) input validation and guardrails, (5) data security and governance, (6) infrastructure security, (7) threat detection and posture management, (8) incident response and business continuity. — [Best practices index](https://docs.aws.amazon.com/prescriptive-guidance/latest/agentic-ai-security/best-practices.html)
- System design recommendations:
  - **1.1** "Use deterministic execution logic unless AI is needed": use coded logic for validation, normalization and user communication, and use an allow list where LLM output drives tool selection, to prevent exfiltration and confused-deputy problems.
  - **1.2** Agent scoping: prefer "disparate worker" agents over a "super agent" when risk tolerance is low.
  - **1.3** Shared memory: put a deterministic proxy in front of it and treat it as partially trusted.
  - **1.4** Isolate sessions: AgentCore Runtime uses per-session identifiers.
  — [System design](https://docs.aws.amazon.com/prescriptive-guidance/latest/agentic-ai-security/best-practices-system-design.html)
- Input validation recommendations:
  - **4.1** Automated prompt-security test suites, for example promptfoo, run on every release, with baselines for injection detection and false positives.
  - **4.2** Deploy Bedrock Guardrails on all Bedrock invocations, with prompt-attack filters "as an essential requirement".
  - **4.3** Log prompts and monitor Guardrails CloudWatch metrics. A rising `SensitiveInformationPolicy` count may indicate an attacker.
  - **4.4** Multi-layer sanitization in code, for example stripping unusual Unicode.
  — [Input validation](https://docs.aws.amazon.com/prescriptive-guidance/latest/agentic-ai-security/best-practices-input-validation.html)
- Data recommendations:
  - **5.2** Restrict AI operations on sensitive systems by putting a "deterministic broker tool" between agents and data sources, with adaptive authentication for high-risk changes.
  - **5.3** Data governance aligned to the authorization system.
  - **5.4** Data loss prevention (DLP) as a defense-in-depth layer.
  — [Data security](https://docs.aws.amazon.com/prescriptive-guidance/latest/agentic-ai-security/best-practices-data.html)
- Infrastructure recommendations:
  - **6.1** Use the AWS SRA generative AI guide and account separation.
  - **6.2** Defense in depth.
  - **6.3** Reduce human access with IaC, immutable deployments and break-glass procedures.
  - **6.4** Edge protection with AWS WAF rate-based rules.
  — [Infrastructure](https://docs.aws.amazon.com/prescriptive-guidance/latest/agentic-ai-security/best-practices-infrastructure.html)

**OWASP**
- OWASP Top 10 for LLM Applications 2025:
  - LLM01 Prompt Injection
  - LLM02 Sensitive Information Disclosure
  - LLM03 Supply Chain
  - LLM04 Data and Model Poisoning
  - LLM05 Improper Output Handling
  - LLM06 Excessive Agency
  - LLM07 System Prompt Leakage
  - LLM08 Vector and Embedding Weaknesses
  - LLM09 Misinformation
  - LLM10 Unbounded Consumption
  — [OWASP GenAI LLM Top 10](https://genai.owasp.org/llm-top-10/)
- OWASP Top 10 for Agentic Applications for 2026 (published 2025-12-09):
  - ASI01 Agent Goal Hijack
  - ASI02 Tool Misuse
  - ASI03 Identity & Privilege Abuse
  - ASI04 Agentic Supply Chain Vulnerabilities (poisoned MCP/A2A components)
  - ASI05 Unexpected Code Execution
  - ASI06 Memory & Context Poisoning
  - ASI07 Insecure Inter-Agent Communication
  - ASI08 Cascading Failures
  - ASI09 Human-Agent Trust Exploitation (polished explanations that lead humans to approve harmful actions)
  - ASI10 Rogue Agents
  — [OWASP GenAI blog, 2025-12-09](https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agent); [resource page](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026)
- The Agentic Top 10 supplements the LLM Top 10 rather than replacing it. — [OWASP resource](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications/) (per search snippet)

**MITRE ATLAS**
- MITRE's Center for Threat-Informed Defense (May 2026) says its Secure AI work helped add "45+ new Techniques and Sub-Techniques" to ATLAS and plans an ATLAS AI Agent tool. — [CTID Secure AI v2](https://ctid.mitre.org/blog/2026/05/06/secure-ai-v2-release)
- Agent techniques added in late 2025 (secondary sources: Zenity/MITRE collaboration) include AI Agent Context Poisoning (AML.T0080), Modify AI Agent Configuration (AML.T0081), RAG Credential Harvesting (AML.T0082) and Exfiltration via AI Agent Tool Invocation (AML.T0086). Sources disagree on counts and version numbers, so verify against the official ATLAS changelog. — [Vectra summary](https://vectra.ai/topics/mitre-atlas); [dev.to](https://dev.to/brennhill/mitre-atlas-now-has-agentic-attack-techniques-3815)
- A draft CSA research note (2026-03-27) argues ATLAS still lacks agent control-plane techniques such as orchestrator hijacking and agent-to-agent lateral movement. — [CSA Labs](https://labs.cloudsecurityalliance.org/research/csa-research-note-atlas-agentic-gap-analysis-20260327/)

### Inferences
- Threat-model the agent against both OWASP lists:
  - **Indirect injection via scraped job pages or inbound recruiter email:** LLM01 and ASI01.
  - **Gmail send or calendar-write misuse:** LLM06, ASI02 and ASI03.
  - **Memory of past applications:** ASI06.
  - **Leaking resume or PII:** LLM02.
  - **Runaway loops and cost:** LLM10.
  - **User rubber-stamping drafted emails:** ASI09.
- The strongest structural control the guidance supports is Prescriptive Guidance 1.1. Keep the Step Functions state machine deterministic and use the LLM only for summarizing and drafting. Write actions (send email, create event) should run as fixed Lambda tasks behind an approval step, not as free-form model tool calls.

### Gaps
- I could not fetch the body of the AWS Security Blog post on the scoping matrix, so its publication date and authors are unconfirmed. The search snippet suggested late 2025.
- I did not obtain the original Generative AI Security Scoping Matrix details (Scopes 1–5: consumer app to self-trained model). It is older material from 2023–24.
- I did not cover the AWS threat-modeling-for-GenAI guidance (for example Threat Composer with GenAI examples).
- I did not fetch the "Four security principles for agentic AI systems" blog. The page body did not load.

## Q3. Concrete controls: identity, OAuth tokens, prompt injection, tool authorization, network, audit, PII

### Takeaway
AWS's agent-specific controls are:
- **Distinct agent identities**, with user context carried as signed token claims rather than the agent assuming the user's role (AGENTSEC03).
- **The AgentCore Identity token vault** for third-party OAuth tokens, optionally encrypted with a customer-managed KMS key.
- **AgentCore Policy (Cedar)**, GA since 2026-03-03, enforced at AgentCore Gateway for deterministic tool-call authorization outside the model.
- **Bedrock Guardrails plus `ApplyGuardrail` on tool results.** Model-call guardrails do not inspect tool results, so indirect injection from web pages and email needs separate checks.
- **Model invocation logging**, which is off by default and must be enabled.

### Cited Findings
**Identity and least privilege**
- AGENTSEC03 covers two patterns: acting on behalf of a user, bounded by that user's permissions, and acting autonomously (schedule, event or another agent). Its best practices are BP01 strong authentication for agent identities, BP02 separating agent and human permissions, BP03 least privilege with dynamic boundaries, and BP04 regular permission audits. — [AGENTSEC03](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentsec03.html)
- Key capability-intent statements:
  - "When an agent acts on behalf of a user, the user context propagates as signed token claims through the call chain without the agent ever assuming the user's credentials."
  - Agents use "short-lived credentials, permission boundaries, and IAM Conditions."
  - Audit trails attribute every action "unambiguously to either an agent or a human actor."
  — [AGENTSEC03](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentsec03.html)
- Anti-patterns called out:
  - Shared or static API keys with no rotation.
  - Expanding permissions in reaction to access-denied errors ("privilege creep").
  - Access reviews on an annual human cadence.
  - "Delegated access implemented by having the agent assume a user's role rather than carrying user context as signed token claims."
  — [AGENTSEC03](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentsec03.html)

**OAuth token storage (AgentCore Identity)**
- The token vault stores user OAuth access and refresh tokens. It supports two-legged (machine-to-machine) and three-legged (on-behalf-of-user) OAuth. For Google, the agent calls `GetResourceOauth2Token`. — [AgentCore Identity docs](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/key-features-and-benefits.html); [AWS ML Blog intro](https://aws.amazon.com/blogs/machine-learning/introducing-amazon-bedrock-agentcore-identity-securing-agentic-ai-at-scale) (per search summary)
- Vault encryption uses AWS-owned keys by default. A customer-managed KMS key can be set with `SetTokenVaultCMK` (key ARN only, not an alias). Only single-Region symmetric keys are supported, and the key policy must trust the AgentCore Identity service principal. — [Identity data encryption](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/identity-data-encryption.md); [SetTokenVaultCMK API](https://docs.aws.amazon.com/bedrock-agentcore-control/latest/APIReference/API_SetTokenVaultCMK.html)
- The OAuth client secret can be referenced from your own Secrets Manager secret, optionally with a CMK, if the service principal has `kms:Decrypt`. Alternatively, private-key JWT client authentication with a KMS asymmetric key keeps the private key inside KMS. — [AWS ML Blog: Secrets Manager refs](https://aws.amazon.com/blogs/machine-learning/reference-your-own-aws-secrets-manager-secrets-in-amazon-bedrock-agentcore-identity/); [AWS ML Blog: private key JWT](https://aws.amazon.com/blogs/machine-learning/authenticate-with-private-key-jwt-using-amazon-bedrock-agentcore-identity)

**Tool-call authorization (AgentCore Policy / Cedar)**
- Policy in AgentCore became GA on **2026-03-03** in 13 Regions, including us-east-1, us-east-2 and us-west-2. Policies live in a policy engine attached to an AgentCore Gateway. The Gateway intercepts agent-to-tool traffic and allows or denies each request. Policies are written in Cedar or in natural language that is converted to Cedar. The policy runs outside agent code, so security teams can set rules without changing the agent. — [AWS What's New, Mar 2026](https://aws.amazon.com/about-aws/whats-new/2026/03/policy-amazon-bedrock-agentcore-generally-available); [AWS Security Blog: why Cedar](https://aws.amazon.com/blogs/security/why-policy-in-amazon-bedrock-agentcore-chose-cedar-for-securing-agentic-workflows/)
- The starter-toolkit docs list limits of a 200 KB schema, 1,000 policies per engine and 1,000 engines per account. — [AgentCore starter toolkit docs](https://aws.github.io/bedrock-agentcore-starter-toolkit/user-guide/policy/overview.html) (per search summary)
- AGENTSEC02 says "Every tool invocation is authorized against a declarative policy before execution, with the agent identity and the originating user context propagated." It also says high-risk mutating operations stop at a HITL checkpoint and rate limits cap runaway loops. — [AGENTSEC02](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentsec02.html)
- AGENTSEC02 anti-patterns:
  - Tool access "enforced only by the agent's reasoning."
  - No schema validation on model-generated parameters.
  - Tool registries kept as static documents rather than enforced at the gateway.
  - "Rate limiting treated as a cost control rather than as a security control."
  — [AGENTSEC02](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentsec02.html)

**Prompt-injection defense for untrusted content (web pages, inbound email)**
- AGENTSEC08 says "Indirect prompt injection through retrieved documents, web pages, and API responses is treated as a first-class risk and filtered with the same rigor applied to direct user inputs". Outputs are inspected for PII and credentials on every outbound path, including memory writes and audit logs. Its best practices are BP01 (multi-layer input validation and prompt-injection defense) and BP02 (output filtering for sensitive information). — [AGENTSEC08](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentsec08.html)
- The Guardrails prompt-attack filter evaluates only content inside input tags. Untagged content is not filtered for prompt attacks. — [Bedrock docs: prompt attacks](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-prompt-attack.html) (per search snippet)
- AWS's own blog says Bedrock Agents do not pass tool input and output through guardrails. It recommends calling `ApplyGuardrail` from the action-group Lambda on tool I/O. — [AWS ML Blog: indirect prompt injection](https://aws.amazon.com/blogs/machine-learning/securing-amazon-bedrock-agents-a-guide-to-safeguarding-against-indirect-prompt-injections) (per search snippet)
- One third-party test on AWS Builder Center (small sample, unofficial) found the model-call guardrail caught 0 of 10 indirect injections, while `ApplyGuardrail` on tool results caught 7. — [AWS Builder Center post](https://builder.aws.com/content/3M0nQxns4ynZ90HCPm0FtgETouC/i-put-amazon-bedrock-guardrails-in-front-of-my-agent-heres-what-still-got-through)

**Audit logging**
- Bedrock model invocation logging is **disabled by default**. It sends full request and response bodies (inline up to 100 KB, larger bodies to S3) and metadata to CloudWatch Logs and/or S3 in the same account and Region. Each entry includes `identity.arn`, token counts and optional caller `requestMetadata` tags. It covers Converse, ConverseStream, InvokeModel and InvokeModelWithResponseStream on `bedrock-runtime` only. Calls through `bedrock-mantle` are not captured. SSE-KMS is supported. — [Bedrock invocation logging docs](https://docs.aws.amazon.com/bedrock/latest/userguide/model-invocation-logging.html)

### Inferences
- **OAuth tokens:** Store Gmail and Calendar refresh tokens in the AgentCore Identity token vault with a CMK, not in Aurora or Lambda environment variables. Request the narrowest Google scopes, for example `gmail.send` or `gmail.compose` instead of full mailbox scope.
- **Invocation logs contain PII:** These logs will hold full prompts with resume content and email bodies. Encrypt the bucket and log group with a CMK, set retention and lifecycle policies, and restrict read access.
- **Untrusted content:** Treat SES inbound mail and AgentCore Browser page content as untrusted:
  - Wrap it in guardrail input tags or call `ApplyGuardrail` before the reasoning step.
  - Strip HTML and hidden text.
  - Never let content from those sources directly trigger send or calendar tools. Route those through Cedar policy and HITL.
- **Agent vs. user identity:** In a single-user personal app the distinction still matters for audit. Use a dedicated Lambda/Runtime role for the agent and put the user's identity in token claims or `requestMetadata`.

### Gaps
- I did not verify PrivateLink and VPC interface endpoints for `bedrock-runtime` and AgentCore, AgentCore Browser network isolation or VPC options, Amazon Macie for S3 PII discovery, Guardrails PII redaction modes, or data-retention defaults. These are well-known features, but I fetched no primary source for them, so treat them as unverified in these notes.
- The AgentCore Identity Google consent-flow specifics (scopes, refresh handling) were not confirmed.
- I did not check whether AgentCore Policy can authorize based on end-user identity claims. The GA announcement does not say.

## Q4. Cost control: Bedrock pricing levers, AgentCore pricing, budgets and unit economics

### Takeaway
The main Bedrock levers are:
- Batch inference at about 50% off on-demand
- The Flex service tier at 50% off Standard (Priority costs 75% more)
- Prompt caching, up to 90% off cached input and up to 85% lower latency
- Model distillation, up to 75% cheaper
- Global cross-region inference, which is generally cheaper than geographic
- Provisioned Throughput and Reserved tiers

New in **December 2026 (gated preview)**: **Amazon Bedrock Gateway** sets per-user, group or role dollar budgets and stops requests at the limit, and **smart routing** claims up to 50% lower cost. Older Intelligent Prompt Routing (2024–25) claimed up to 30%.

AgentCore is consumption-priced per second. CPU is not billed during I/O wait, which matters for an agent that mostly waits on the LLM and the browser.

### Cited Findings
**Bedrock pricing levers**
- Batch inference: select Anthropic, Meta, Mistral and Amazon models are "at a 50% lower price compared to on-demand." Service tiers: Priority is a 75% premium over Standard, and Flex is a 50% discount. Global CRIS is generally cheaper than US CRIS. Provisioned Throughput is hourly per model unit, with no-commit, 1-month and 6-month options. A Reserved tier is available for Anthropic through the account team. The page also notes Claude Sonnet 5.5 cache-read pricing drops 50% from 2026-10-07. — [Bedrock pricing](https://aws.amazon.com/bedrock/pricing/)
- The Bedrock cost-optimization page claims:
  - Prompt caching: "reduce costs up to 90% and latency up to 85% for supported models"
  - Model distillation: "up to 75% less expensive … less than 2% accuracy loss for use cases like RAG"
  - Smart routing (preview): "40-50% in early results", with shadow mode available
  - Bedrock Gateway (preview): per-user, group or role dollar budgets
  — [Bedrock cost optimization](https://aws.amazon.com/bedrock/cost-optimization)
- **Bedrock Gateway and smart routing**, announced 2026-12-01 in gated preview:
  - The Gateway sets dollar limits per user, group or IAM role. Requests stop before reaching the model once a limit is hit.
  - Limit changes are recorded in CloudTrail, and the remaining budget is shown in each response.
  - It can alert or stop all Bedrock spend in the account.
  - Smart routing replaces the model ID with a router ID. It supports Anthropic and OpenAI models in preview and claims "up to 50% lower cost". Customer anecdotes: Monday.com 57% and Bundesliga 35%.
  — [About Amazon, 2026-12-01](https://www.aboutamazon.com/news/aws/amazon-bedrock-gateway-smart-routing-reduced-ai-costs)
- The earlier Intelligent Prompt Routing (preview December 2024, later GA) claimed up to 30% cost reduction. — [AWS News Blog, Dec 2024](https://aws.amazon.com/blogs/aws/reduce-costs-and-latency-with-amazon-bedrock-intelligent-prompt-routing-and-prompt-caching-preview) (older material)
- A third-party AWS Builder Center post says prompt caching does not stack with the batch API. This is unconfirmed by an official source. — [AWS Builder Center](https://builder.aws.com/content/3LkWKXVjWGvwnMQtghzcdESOe0E/your-ai-bill-is-rising-while-token-prices-fall-six-levers-to-fix-it-on-amazon-bedrock)

**AgentCore pricing (consumption-based; figures as listed on the pricing page, region assumed US East)**

| Component | Price | Notes |
| --- | --- | --- |
| Runtime, ARM, consumption | $0.1276/vCPU-hr; $0.0169/GB-hr | Per-second billing. CPU scales to zero during I/O wait. Memory is billed until reclaimed after 120 s idle. Committed baseline is cheaper ($0.0997/vCPU-hr ARM). |
| Browser | $0.0895/vCPU-hr; $0.00945/GB-hr | Per-second billing. CPU is free during I/O wait. Browser Profiles storage is billed at S3 Standard rates from 2026-04-15. |
| Gateway | $0.005 per 1k invocations; $0.025 per 1k search calls; $0.02 per 100 tools indexed per month | |
| Identity | $0.010 per 1k token or API-key requests for non-AWS resources | Free when used through Runtime or Gateway |
| Memory | Short-term: $1.00/GB ingest, $0.20/GB retrieve. Long-term: $0.75 per 1k records-month (built-in), $0.50 per 1k retrievals | |
| Observability | Billed at CloudWatch rates | |
| Policy | $0.000025 per authorization request | Natural-language authoring rate has an internal inconsistency on the page |
| Evaluations | $0.50 per 1k orchestration tasks | |

— [AgentCore pricing](https://aws.amazon.com/bedrock/agentcore/pricing/)

**Lens guidance on cost**
- AGENTCOST01 anti-pattern: "Teams run agents without explicit iteration caps, confidence thresholds, or token budgets." Capability intent: reasoning cycles are "bounded by explicit termination conditions and confidence-based exits." Routing should use rules or lightweight classifiers where AI supervision isn't needed. — [AGENTCOST01](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentcost01.html)
- AGENTCOST02 best practices: BP01 tiered model selection, BP02 token-efficient prompts, BP03 intelligent caching, BP04 model customization only for high-volume recurring tasks. Metrics to track per model tier: "Cost-per-correct-response, token consumption, cache hit rate, and cascade escalation rate." It warns that system prompts and tool catalogs accumulate into a "fixed input-token tax". — [AGENTCOST02](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentcost02.html)
- AGENTCOST05 covers cost visibility and attribution across multi-agent workflows. — [Agentic AI Lens – Cost](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/cost-optimization.html)

**Attribution and tagging**
- Application inference profiles let you attribute Bedrock cost by application or workload: tag the profile and call it by ARN instead of the model ID. Cost allocation tags must be activated in Billing, take up to 24 hours to appear and are not retroactive. Profiles cover on-demand invocation only. A CloudFormation resource exists (`AWS::Bedrock::ApplicationInferenceProfile`). — [Bedrock docs: application inference profiles](https://docs.aws.amazon.com/bedrock/latest/userguide/cost-mgmt-application-inference-profiles.html); [AWS What's New, Nov 2024](https://aws.amazon.com/about-aws/whats-new/2024/11/amazon-bedrock-cost-allocation-tags-inference-profiles) (older material)
- Invocation logs carry `inputTokenCount`, `outputTokenCount`, `identity.arn` and optional `requestMetadata` tags. A CloudWatch Logs Insights query can aggregate tokens per principal, which supports per-run and per-task cost attribution. — [Bedrock invocation logging docs](https://docs.aws.amazon.com/bedrock/latest/userguide/model-invocation-logging.html)
- Older AWS guidance says AWS Budgets works at account level, so per-user hard limits have required custom code, such as AgentCore Gateway interceptors returning 403 `BUDGET_EXCEEDED`. — [AWS ML Blog: rate limits on AgentCore Gateway](https://aws.amazon.com/blogs/machine-learning/configure-rate-limits-for-ai-traffic-on-agentcore-gateway/); [aws-samples interceptor](https://github.com/aws-samples/sample-agentcore-gateway-usage-interceptor) (per search summary)

### Inferences
- **Cost lever fit for a single-user, low-volume, latency-tolerant job-application agent:**
  - **Best fit:** Batch or Flex tier for non-urgent bulk work such as scoring job postings overnight, prompt caching for the stable system prompt plus resume context, and a cheap model (Haiku-class) for classification and extraction with Sonnet or Opus for drafting.
  - **Not worth it at this scale:** Provisioned Throughput and distillation.
- **Token budget per run:** Track it explicitly. Enforce `maxTokens` and an iteration cap in the Step Functions loop, and emit cost per application (tokens × price + Browser seconds + Lambda) as a custom metric. This matches AGENTCOST01, AGENTCOST02 and AGENTCOST05.
- **Account-level backstop:** Use AWS Budgets with alerts and Cost Anomaly Detection, plus a tagged application inference profile.

### Gaps
- I did not fetch current per-token Claude prices on Bedrock (Sonnet, Haiku, Opus, including cache read and write). The pricing table did not render.
- I did not fetch AWS Budgets or Cost Anomaly Detection documentation directly. Their standard features are not cited here.
- Bedrock Gateway preview details are missing: reset periods, regions and whether it works with AgentCore Runtime.

## Q5. Governance and responsible AI

### Takeaway
Governance guidance converges on four things:
- Audit-grade traceability: invocation logging, OTEL tracing through AgentCore Observability, CloudTrail.
- Continuous evaluation and regression testing of prompts and models on every release (Prescriptive Guidance 4.1, AGENTOPS06).
- IaC-driven change management (GenAI Lens GENOPS04, Prescriptive Guidance 6.3).
- Tiered human oversight tied to action reversibility.

The November 2025 Responsible AI Lens is AWS's formal responsible-AI review framework.

### Cited Findings
- On 2025-11-18 AWS launched a new **Responsible AI Lens** alongside the updated ML and GenAI lenses. — [AWS What's New, Nov 2025](https://aws.amazon.com/about-aws/whats-new/2025/11/new-aws-well-architected-lenses-ai-ml-workloads)
- The Agentic AI Lens builds governance into its practices:
  - Transparency: "Agent decisions are logged, traced, and auditable, enabling teams to reconstruct exactly what happened during any execution" (AGENTOPS05).
  - Goal alignment through evaluation frameworks (AGENTOPS06).
  - The operational excellence pillar includes "prompt lifecycle management, behavioral monitoring, and human-in-the-loop governance."
  — [Agentic AI Lens](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentic-ai-lens.md)
- Prescriptive Guidance:
  - Catalog test outputs for benchmarking "because system behavior might change with LLM and application updates", and run security prompt evaluations in CI on every configuration change or release (4.1).
  - Automate the GenAI lifecycle with IaC (links GENOPS04-BP01), use immutable infrastructure and break-glass procedures, and use multiple environments (6.3).
  — [Input validation](https://docs.aws.amazon.com/prescriptive-guidance/latest/agentic-ai-security/best-practices-input-validation.html); [Infrastructure](https://docs.aws.amazon.com/prescriptive-guidance/latest/agentic-ai-security/best-practices-infrastructure.html)
- AGENTSEC08 says guardrail decisions should be logged "with enough context to support compliance auditing" and that guardrails need ongoing tuning rather than "one-time configuration". — [AGENTSEC08](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentsec08.html)
- Bedrock Gateway (preview) records every budget-limit change in CloudTrail. — [About Amazon, 2026-12-01](https://www.aboutamazon.com/news/aws/amazon-bedrock-gateway-smart-routing-reduced-ai-costs)

### Inferences
- **For a portfolio CDK project, minimum governance evidence:**
  - Prompts versioned in git (or Bedrock Prompt Management) and deployed with CDK.
  - A promptfoo or AgentCore Evaluations regression suite gating deploys.
  - Invocation logging and CloudTrail enabled with retention.
  - A documented scope classification (Scope 2 or 3 on the AWS matrix).
  - A short threat model mapped to OWASP LLM and ASI IDs.
- **ASI09 (human-agent trust exploitation):** An approval UI should show the raw source (job page or email) alongside the agent's draft, not only the agent's summary.

### Gaps
- I did not fetch AWS Responsible AI policy or AI Service Cards content (for example Anthropic Claude model cards on Bedrock). Their contents are not captured.
- I did not fetch the Responsible AI Lens pillar and question structure.
- No re:Invent 2025 or 2026 security session content was retrieved.
