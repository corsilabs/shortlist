# Orchestrating, evaluating, and observing agentic AI on AWS, with emphasis on HITL (2025-2026)

Research date: 2026-12-09. Design under test: Step Functions as the deterministic outer workflow, Bedrock/AgentCore agents inside steps, human approval via task tokens, "earned autonomy" levels. Sources are dated where possible. Older material is flagged.

## Q1. Orchestration: what AWS recommends, and when to use a deterministic workflow vs an agent-driven one

### Takeaway
AWS guidance clearly supports a hybrid: put deterministic, auditable control flow in Step Functions or code, and use agents only where reasoning over unstructured input adds value. As of June 2026, Step Functions has a first-party AgentCore agent step, which directly supports the "Step Functions outer, agents inside steps" design. One caveat: AgentCore integrations are request-response only, so the human-approval wait has to be a separate `.waitForTaskToken` state.

### Cited Findings
- AWS Prescriptive Guidance ("Agentic AI on serverless") describes two orchestration models. Rule-based orchestration uses Step Functions: "steps are explicitly defined, and transitions are condition-based." Its benefits are "strong auditability and visibility," built-in error handling, retries and parallelism. AI-native orchestration uses Bedrock Agents or AgentCore, where "the LLM determines the workflow dynamically." The stated best practice is: "use Step Functions for controlled processes and Amazon Bedrock Agents for natural language interaction and flexible goal fulfillment." — [AWS PG: Orchestration models](https://docs.aws.amazon.com/prescriptive-guidance/latest/agentic-ai-serverless/orchestration-models.html)
- The same page has a comparison table. For "Requires fine-grained audit trail", Step Functions gives a "Full state trace" while agents give a "Limited trace, depending on agent logs." For "Deterministic workflow", Step Functions is "Ideal" and agents are "Not needed". It also suggests AgentCore agents coordinate "through EventBridge or Step Functions... to ensure deterministic, auditable outcomes," with EventBridge providing "deterministic, auditable event routing." — [AWS PG: Orchestration models](https://docs.aws.amazon.com/prescriptive-guidance/latest/agentic-ai-serverless/orchestration-models.html)
- AWS Prescriptive Guidance "Agentic AI patterns and workflows on AWS" separates agent patterns (single-agent design templates) from agentic workflow patterns such as prompt chaining, routing and agent choreography. Its design principles say to implement coded logic for deterministic execution and to use AI where it adds value that code cannot. The Well-Architected Generative AI Lens describes "LLM-augmented workflows," where code paths are largely deterministic and individual steps use an LLM. These come from search summaries; I did not read the full pages. — [AWS PG: Agentic workflow patterns](https://docs.aws.amazon.com/prescriptive-guidance/latest/agentic-ai-patterns/agentic-workflow-patterns.html); [AWS PG: Agentic AI patterns intro](https://docs.aws.amazon.com/prescriptive-guidance/latest/agentic-ai-patterns/introduction.html); [WA GenAI Lens: agentic AI](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/agentic-ai.md)
- **New, June 3, 2026:** Step Functions can now include an "AI agent reasoning step" through the AgentCore managed harness, which is itself in preview. You declare the model, tools and behavior as configuration, and AgentCore runs the agent loop. Other details:
  - Per-invocation overrides of model, system prompt and tools.
  - A session ID persists agent context within or across executions.
  - Agents can run in parallel or in sequence.
  - Execution history shows agent input, output, token usage and duration, with links to agent-turn details in CloudWatch.
  - Human approval before critical actions uses Step Functions' existing approval steps.
  - Regions: us-east-1, us-west-2, eu-central-1, ap-southeast-2.
  - No extra integration charge.
  — [AWS What's New, 2026-06-03](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-step-functions-agentcore)
- In the Step Functions integration table, Amazon Bedrock AgentCore supports Request Response only, with no `.sync` and no `.waitForTaskToken`. Amazon Bedrock (InvokeModel and related) supports Request Response, `.sync` and `.waitForTaskToken` in Standard workflows. Express workflows support only Request Response, so callbacks need Standard workflows. — [Step Functions docs: integration patterns](https://docs.aws.amazon.com/step-functions/latest/dg/connect-to-resource.html)
- A community talk (Japanese, July 2026) also notes that the AgentCore harness integration is request-response only, so human-approval waits need a separate `waitForTaskToken` state. This is secondary but consistent with the integration table above. — [Speaker Deck, JAWS-UG 2026-07-05](https://speakerdeck.com/kasacchiful/20260705jawsug-hokurikushinkansen-agentcore-hitl-workflow)
- AWS published a Compute Blog post, "Validating multi-agent decisions with Step Functions and Bedrock AgentCore," on this exact hybrid pattern. I could not retrieve the body. — [AWS Compute Blog](https://aws.amazon.com/blogs/compute/validating-multi-agent-decisions-with-step-functions-and-bedrock-agentcore/)
- Lambda durable functions were announced at re:Invent 2025 as an alternative wait-and-resume primitive for Lambda-based orchestration. Builder Center authors present them as a newer option for human approval gates, where previously "the standard AWS answer was a Step Functions state machine using the waitForTaskToken pattern." This is a community source. — [AWS Builder Center: approval gates with Lambda durable functions](https://builder.aws.com/content/3GTMxRKuPhkWJbjfuI7CajvxvL6/building-human-approval-gates-for-ai-agents-with-lambda-durable-functions)
- Strands Agents multi-agent patterns:
  - **Agents-as-tools:** an orchestrator agent calls specialist agents as tools.
  - **Swarm:** agents hand off to each other through a handoff tool and shared context, and the model decides the order.
  - **Graph:** the developer defines nodes and conditional edges. This is the deterministic option.
  - **Workflow:** tasks with dependencies, where the framework resolves order and parallelism.

  Community guidance: start with a single agent, use Workflow or Graph when the steps are known, and use Swarm only when agents must decide who acts. Patterns can nest; per Strands 1.0, swarms can contain graphs and vice versa. — [AWS Open Source Blog: Strands Agents 1.0](https://aws.amazon.com/blogs/opensource/introducing-strands-agents-1-0-production-ready-multi-agent-orchestration-made-simple); [AWS ML Blog: Multi-agent collaboration patterns with Strands and Nova](https://aws.amazon.com/blogs/machine-learning/multi-agent-collaboration-patterns-with-strands-agents-and-amazon-nova/); [Builder Center: 5 multi-agent patterns in Strands](https://builder.aws.com/content/3Ecodd9aFqsG1SAkQKmqZ2KxPiP/5-multi-agent-patterns-in-strands-agents-which-one-and-when)
- Anthropic, "Building effective agents" (Dec 19, 2024; older than the 2025-2026 window but still the canonical reference):
  - Workflows "orchestrate LLMs and tools through predefined code paths," while agents "dynamically direct their own processes and tool use."
  - Use workflows for well-defined tasks that need predictability, and agents when flexibility and model-driven decisions are needed.
  - Find "the simplest solution possible, and only increasing complexity when needed."
  - Patterns: prompt chaining (with programmatic gates), routing, parallelization, orchestrator-workers, evaluator-optimizer.
  — [Anthropic Engineering](https://www.anthropic.com/engineering/building-effective-agents)

### Inferences
- The proposed design (a deterministic Step Functions outer loop with agents as bounded steps) matches AWS's stated best practice and Anthropic's "workflow first" guidance. It is essentially Anthropic's "prompt chaining with gates" and "routing" at the workflow level, with agents as workers. The June 2026 AgentCore step makes this a first-party pattern instead of a Lambda wrapper.
- Because AgentCore steps are request-response, long agent runs must fit within the task's timeout. The approval wait belongs in a separate `.waitForTaskToken` state, typically through Lambda, SQS, SNS or EventBridge. AgentCore Runtime async tasks are the alternative for approvals that happen inside the agent (see Q2).
- Inside a step, use Strands Graph or Workflow where the sub-steps are known, and reserve Swarm for truly open-ended subproblems. This keeps determinism "all the way down" where possible.

### Gaps
- I could not retrieve the body of the AWS Compute Blog post "Validating multi-agent decisions with Step Functions and Bedrock AgentCore," so its specific recommendations are unverified.
- I did not find AWS guidance specific to agent workloads on Distributed Map or JSONata. Both are general Step Functions features (Distributed Map for large fan-out; JSONata, launched Nov 2024, as a query language replacing JSONPath). I did not fetch sources on them for agent use, so no agent-specific claims are made.
- I did not research Bedrock Agents multi-agent collaboration (supervisor and collaborator agents) in depth this round.
- The harness integration is in preview as of June 2026. GA status by Dec 2026 is unverified.

## Q2. Human-in-the-loop on AWS: approval gates, graduated autonomy, escalation, and what major vendors say

### Takeaway
The AWS Well-Architected Agentic AI Lens (AGENTSEC04-BP02) is the most directly relevant source, and it closely matches the proposed design. It recommends:
- A deterministic, not LLM-based, risk classifier that maps operations to approval tiers.
- `.waitForTaskToken` for Step Functions-driven agents.
- Full decision context stored in S3 before notifying reviewers.
- `TimeoutSeconds` or `HeartbeatSeconds` with Catch-based escalation to a safe default of blocking the operation.
- Auditable approval logs.
- Narrowly scoped, revocable "persistent trust grants," which are effectively earned autonomy.

The AWS Agentic AI Security Scoping Matrix provides a four-level autonomy ladder that can anchor "earned autonomy" levels.

### Cited Findings
- **AGENTSEC04-BP02 "Human-in-the-loop for critical decisions"** (Well-Architected Agentic AI Lens; risk if not implemented: High):
  - Anti-patterns:
    - Routing all actions through review, which causes "reviewer fatigue and rubber-stamp approvals."
    - Giving reviewers only the proposed action without the reasoning chain, data sources or consequences.
    - Approval workflows with no timeout or escalation.
  - The risk classifier must not rely on an LLM exposed to the same untrusted content. Use "deterministic logic (policy engines, rule-based classifiers) as the authoritative signal," with LLM classification as an optional input that is re-checked.
  - Baseline tiers: read-only operations proceed autonomously; low-risk writes need single-reviewer approval; higher-risk operations (financial transactions, data deletion, external communications) need stricter approval (single-reviewer, multi-reviewer or out-of-band).
  - **Persistent trust grants** (approve a pattern once, and matching future operations proceed without re-approval):
    - Bind each grant to a specific command, parameter shape or resource.
    - Tier grants by risk; higher-risk operations are ineligible or need periodic re-confirmation.
    - Make grants auditable and revocable.
    - Never issue wildcard grants.
  - **Step Functions mechanics:**
    - The workflow emits a task token and pauses.
    - The token goes to an approval app via SNS to a queue, SES or a webhook.
    - The approval app, not the reviewer, holds credentials and calls `SendTaskSuccess` or `SendTaskFailure`.
  - Store full decision context (reasoning chain, proposed action, data sources, consequences) in S3 before notifying. Use short-lived presigned URLs for email reviewers.
  - Use `TimeoutSeconds` or `HeartbeatSeconds` plus Catch to escalate: notify secondary reviewers, escalate to management, or fall back to a safe default ("typically blocking the operation").
  - Log reviewer identity, notification and response timestamps, the operation, the decision and escalations. Pair Step Functions CloudWatch execution logs with approval-app logs and AgentCore Observability traces.
  - Periodically review approval metrics for reviewer fatigue and adjust tier thresholds.

  — [WA Agentic AI Lens AGENTSEC04-BP02](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentsec04-bp02.html)
- Same BP, choosing a mechanism by environment:
  - **Step Functions callbacks:** asynchronous workflows with separate reviewer roles.
  - **Bedrock Agents user confirmation:** pauses before a function and returns its name and parameters for a yes/no decision.
  - **Bedrock Agents Return of Control (ROC):** returns the function call so the app can approve, modify or reject it. It is configured per action group. Both Bedrock Agents options suit interactive use where the end user is the approver.
  - **AgentCore Runtime async tasks** (`add_async_task` / `complete_async_task`; `/ping` reports HealthyBusy): long-running and multi-reviewer approvals. Blocking waits must not block the health check, or the session terminates after 15 minutes of unresponsive pings.

  — [WA Agentic AI Lens AGENTSEC04-BP02](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentsec04-bp02.html)
- Step Functions callback mechanics:
  - A `.waitForTaskToken` task can wait up to the one-year execution quota.
  - The token is passed via `$$.Task.Token` (JSONPath).
  - `HeartbeatSeconds` avoids stuck executions; without a `SendTaskHeartbeat`, `SendTaskSuccess` or `SendTaskFailure` in the interval, the task fails with `States.Timeout`.
  - If a callback task times out, a new token is generated.
  - Tokens must be sent by principals in the same AWS account.
  - Callbacks require Standard workflows, not Express.

  — [Step Functions docs: Wait for a Callback with Task Token](https://docs.aws.amazon.com/step-functions/latest/dg/connect-to-resource.html); worked example: [Step Functions human approval tutorial](https://docs.aws.amazon.com/step-functions/latest/dg/tutorial-human-approval.html)
- **AWS Agentic AI Security Scoping Matrix** (no publication date on the page; ©2026):
  - **Scope 1, No Agency:** read-only; a human acts for any change.
  - **Scope 2, Prescribed Agency:** proposes and prepares changes; mandatory HITL approval before execution.
  - **Scope 3, Supervised Agency:** human-initiated; executes multi-step tasks autonomously within bounds with no further HITL; needs continuous monitoring, behavioral validation and "effective shut-off switches."
  - **Scope 4, Full Agency:** self-initiating; minimal human involvement; needs anomaly detection and automated containment.
  - Cross-cutting controls grow with scope, including tamper-evident logs of agent reasoning and circuit breakers.

  — [AWS Agentic AI Security Scoping Matrix](https://aws.amazon.com/ai/security/agentic-ai-scoping-matrix/)
- AWS Prescriptive Guidance "Operationalizing agentic AI on AWS" says oversight must become more adaptive as agents grow more capable, with dynamic and enforceable policy updates, capability gating and runtime constraints. Success should be measured by how well decisions align with intent and policy, not only task completion. In sensitive domains, agents should escalate to human review when thresholds are met and keep full logs. These come from search excerpts; I did not read the full PDF. — [AWS PG: Preparing the business](https://docs.aws.amazon.com/prescriptive-guidance/latest/strategy-operationalizing-agentic-ai/preparing-business.html); [AWS PG: Focus area 4 trust](https://docs.aws.amazon.com/prescriptive-guidance/latest/strategy-operationalizing-agentic-ai/focus-areas-trust.html); [PDF](https://docs.aws.amazon.com/pdfs/prescriptive-guidance/latest/strategy-operationalizing-agentic-ai/strategy-operationalizing-agentic-ai.pdf)
- **Strands Agents interrupts:** hook callbacks can raise interrupts to pause the agent. Currently only `BeforeToolCallEvent` is interruptible, which lets you intercept tool calls for human approval or extra input. The loop returns interrupts to the caller, which responds and resumes. Session management supports persisting and resuming interrupted agents and multi-agent systems. A vended HumanInTheLoop intervention module also exists. — [Strands docs: Interrupts](https://strandsagents.com/docs/user-guide/concepts/interrupts/); [Strands vended HITL API](https://strandsagents.com/docs/api/python/strands.vended_interventions.hitl.hitl/)
- AWS has published domain HITL examples, which I did not fetch: "Human-in-the-loop constructs for agentic workflows in healthcare and life sciences" (AWS ML Blog), "Human-in-the-loop claims processing with Amazon Bedrock AgentCore" (AWS Public Sector Blog), and a re:Invent 2025 session, "Implementing Human-in-the-Loop controls for multi-agent AI systems." — [AWS ML Blog](https://aws.amazon.com/blogs/machine-learning/human-in-the-loop-constructs-for-agentic-workflows-in-healthcare-and-life-sciences); [AWS Public Sector Blog](https://aws.amazon.com/blogs/publicsector/human-in-the-loop-claims-processing-with-amazon-bedrock-agentcore/); [re:Post re:Invent 2025 summary](https://repost.aws/articles/ARoAKFARXvRBOam8zeOs1ZbA/re-invent-2025-implementing-human-in-the-loop-controls-for-multi-agent-ai-systems)
- **OpenAI, "A practical guide to building agents"** (2025):
  - Escalate to humans when failure thresholds are exceeded (for example, repeated failures to understand intent) and for "sensitive, irreversible, or high stakes" actions, "until confidence in the agent's reliability grows." This is an earned-autonomy framing.
  - Rate each tool low, medium or high risk by read-only vs write, reversibility, permissions and financial impact, and pause or escalate before high-risk calls.
  - These points come from secondary summaries of the PDF; check the PDF's guardrails section for exact wording.

  The OpenAI Agents SDK docs separate automatic guardrails from human review, which pauses a run for approval of sensitive actions, and advise placing validation next to the tool that causes the side effect. — [OpenAI guide PDF](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf); [OpenAI dev docs: Guardrails and human review](https://developers.openai.com/api/docs/guides/agents/guardrails-approvals)
- Anthropic (Dec 2024): agents should check in with humans "at checkpoints or when blocked," use stopping conditions such as maximum iterations, and be tested "extensively in sandboxed environments" with guardrails, because autonomy raises cost and the risk of compounding errors. — [Anthropic: Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)

### Inferences
- The proposed "earned autonomy" levels map cleanly onto the Scoping Matrix: Scope 1 is read-only, Scope 2 is propose-then-approve via task token, and Scope 3 runs autonomously within bounds plus a kill switch. AGENTSEC04-BP02's "persistent trust grants" are the AWS-sanctioned way to graduate specific operation patterns from Scope 2 to Scope 3. Grants must be parameter-scoped, risk-tiered, revocable and audited, never wildcards. OpenAI's "until confidence grows" language supports graduating autonomy based on observed reliability.
- **Approval bound to content:** AWS guidance implies, without naming it, that reviewers approve a specific stored decision-context artifact in S3. A robust implementation should hash or version that artifact and have the approval app verify, before calling `SendTaskSuccess`, that the action executed afterwards matches what was approved. For example, the payload is carried via the token and execution re-checks the hash. This is an inference; I found no AWS doc that prescribes hash binding explicitly.
- The risk tier that decides whether a task-token gate is entered should come from a deterministic Choice-state or policy-engine evaluation, not from the agent's self-assessment. AGENTSEC04-BP02 is explicit on this.
- Use `HeartbeatSeconds` or `TimeoutSeconds` on every approval state, with Catch routing to escalation, and a default deny when no one responds.

### Gaps
- I found no AWS source that formally defines "earned autonomy" with promotion criteria (for example, N successful approvals or an eval pass rate). The criteria must be designed by the team; persistent trust grants are the closest AWS concept.
- Amazon A2I (Augmented AI) was not researched this round. It is an older service (2019-2020) for human review of ML predictions, and I found no 2025-2026 AWS guidance positioning it for agent approvals. The Agentic AI Lens does not mention it in AGENTSEC04-BP02.
- The full text of OpenAI's guide was seen only via secondary summaries.
- Google and Microsoft agent design guidance was not checked for cross-reference.

## Q3. Evaluation before and after deployment

### Takeaway
On AWS, the main agent-evaluation service is now AgentCore Evaluations (preview Dec 2, 2025; GA Mar 31, 2026). It supports on-demand, batch, dataset and online (sampled production) evaluation, with:
- LLM-as-judge built-in evaluators.
- Custom LLM-judge and Lambda code-based evaluators.
- Deterministic trajectory-match evaluators against expected tool-call sequences.

Bedrock Evaluations still covers model and RAG evaluation. The Well-Architected Agentic AI Lens makes behavioral eval thresholds a blocking CI/CD gate. Anthropic's January 2026 guidance adds methodology: capability vs regression suites, pass^k for consistency, starting with 20-50 tasks, grading outcomes over exact paths, and reading transcripts.

### Cited Findings
- AgentCore Evaluations timeline: preview announced Dec 2, 2025 (re:Invent) in four regions, then GA Mar 31, 2026. Secondary localized pages list nine regions at GA. — [AWS What's New, preview 2025-12](https://aws.amazon.com/about-aws/whats-new/2025/12/amazon-bedrock-agentcore-policy-evaluations-preview); [AWS What's New, GA 2026-03](https://aws.amazon.com/about-aws/whats-new/2026/03/agentcore-evaluations-generally-available)
- AgentCore Evaluations integrates with Strands and LangGraph via OpenTelemetry and OpenInference instrumentation. Traces are converted to a unified format and scored with LLM-as-a-Judge for built-in and custom evaluators. Evaluation modes and features listed in the docs:
  - online, on-demand, batch and dataset evaluation
  - dataset generation
  - simulation
  - insight, third-party and skill evaluators

  Quotas: 1,000 evaluation configurations per Region by default, and up to 1M input/output tokens per minute in large regions. — [AgentCore docs: Evaluations](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/evaluations.html)
- Built-in evaluators use IDs like `Builtin.Helpfulness` and `Builtin.Correctness`. Their judge models and prompt templates cannot be modified. — [AgentCore docs: Built-in evaluators](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/built-in-evaluators-overview.html); [CDK BuiltinEvaluator](https://docs.aws.amazon.com/cdk/api/v2/docs/@aws-cdk_aws-bedrock-agentcore-alpha.BuiltinEvaluator.html)
- Online evaluation continuously samples a configurable percentage of traces, scores them with up to 10 evaluators (built-in and/or code-based), and surfaces results in the CloudWatch observability dashboard. Code-based evaluators run on AWS Lambda.

  Ground truth (`expectedResponse`, `assertions`, `expectedTrajectory`) can be supplied via `evaluationReferenceInputs`. Built-in trajectory evaluators (`TrajectoryExactOrderMatch`, `TrajectoryInOrderMatch`, `TrajectoryAnyOrderMatch`) compare actual tool-call sequences to expected ones deterministically.

  These details come from search summaries of AWS ML blogs and docs. — [AWS ML Blog: Build reliable AI agents with AgentCore Evaluations](https://aws.amazon.com/blogs/machine-learning/build-reliable-ai-agents-with-amazon-bedrock-agentcore-evaluations); [AWS ML Blog: custom code-based evaluators](https://aws.amazon.com/blogs/machine-learning/build-custom-code-based-evaluators-in-amazon-bedrock-agentcore/); [AgentCore docs: Evaluation terminology](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/evaluations-terminology.html)
- CloudWatch GenAI observability added support for AgentCore Evaluations results (Dec 2025). — [AWS What's New 2025-12](https://aws.amazon.com/about-aws/whats-new/2025/12/cloudwatch-genai-observability-agentcore-evaluations)
- AWS also published guides on running AgentCore evaluations in GitHub Actions CI and on using DeepEval and "AutoEval" alongside built-ins. I could not retrieve the article bodies. — [AWS ML Blog: Automated agent evaluation with AgentCore and GitHub Actions](https://aws.amazon.com/blogs/machine-learning/automated-agent-evaluation-with-amazon-bedrock-agentcore-and-github-actions/); [AWS ML Blog: The agent evaluation playbook: built-in, DeepEval and AutoEval on AgentCore](https://aws.amazon.com/blogs/machine-learning/the-agent-evaluation-playbook-built-in-deepeval-and-autoeval-on-agentcore/)
- **AGENTOPS03-BP02** (Agentic AI Lens; risk: High):
  - Pipeline stages: Source (code, prompts, configs and evaluation datasets) → Build → Evaluate (behavioral eval via Amazon Bedrock Evaluations) → Security scan (prompt injection, IAM scope) → Deploy.
  - Task completion accuracy, hallucination rate and tool selection accuracy "need explicit thresholds that block promotion."
  - Start thresholds at the current baseline and tighten them as the track record grows.
  - Anti-pattern: running only unit tests without behavioral evals.

  — [WA Agentic AI Lens AGENTOPS03-BP02](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentops03-bp02.html)
- AWS AgentOps guidance recommends evaluating at the tool, turn, session and system levels in both development and production, with HITL tests and checks for unauthorized agent actions in the test-and-release stage. A manual approval gate has a lead engineer or product owner review eval results before promotion to staging. These come from search excerpts. — [AWS ML Blog: AgentOps with AgentCore](https://aws.amazon.com/blogs/machine-learning/agentops-operationalize-agentic-ai-at-scale-with-amazon-bedrock-agentcore/); [AWS PG: Agent ops maturity roadmap – platform operations](https://docs.aws.amazon.com/prescriptive-guidance/latest/agent-ops-maturity-roadmap-for-enterprise-ai/platform-operations.html)
- Bedrock Evaluations: RAG evaluation became GA in March 2025. It covers Bedrock Knowledge Bases and custom RAG pipelines, evaluating retrieval alone or retrieval plus generation, with LLM-as-a-judge scoring and explanations. — [AWS What's New 2025-03 RAG eval GA](https://aws.amazon.com/about-aws/whats-new/2025/03/amazon-bedrock-rag-evaluation-generally-available); [AWS News Blog: RAG evaluation and LLM-as-a-judge in Bedrock](https://aws.amazon.com/blogs/aws/new-rag-evaluation-and-llm-as-a-judge-capabilities-in-amazon-bedrock)
- Open-source tooling used with Bedrock: AWS published an open-source Bedrock Agent Evaluation framework. It uses Ragas for RAG metrics and Bedrock LLM-as-judge for chain-of-thought and text-to-SQL, and sends results and parsed traces to Langfuse. The post notes that Bedrock's built-in evals "lack metrics specifically designed for Amazon Bedrock Agents." This post predates AgentCore Evaluations. — [AWS ML Blog: Evaluate Bedrock Agents with Ragas and LLM-as-a-judge](https://aws.amazon.com/blogs/machine-learning/evaluate-amazon-bedrock-agents-with-ragas-and-llm-as-a-judge)
- **Anthropic, "Demystifying evals for AI agents" (Jan 9, 2026):**
  - Agent evals combine code-based, model-based and human graders over the transcript (trajectory) and/or the outcome (final environment state).
  - Capability evals start at low pass rates. Regression evals should sit near 100%, and capability tasks graduate into the regression suite.
  - pass@k (any success in k tries) vs pass^k (all k succeed). Customer-facing agents need pass^k; for example, 75% per trial gives about 42% pass^3.
  - Start with 20-50 tasks drawn from real failures.
  - Grade outcomes rather than rigid step order.
  - "Read the transcripts!"
  - Use human graders to calibrate LLM judges.
  - Run automated evals on every agent change and model upgrade in CI.
  - Offline evals and production monitoring are complementary, and A/B tests validate significant changes.

  — [Anthropic Engineering: Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)

### Inferences
- **Pre-deployment:** a golden dataset of 20-50 or more real-failure tasks run through AgentCore dataset or batch evaluation (or Bedrock Evaluations) as a CI gate. Combine trajectory evaluators where tool order matters (for example, "must call the policy-check tool before write"), outcome checks via Lambda code-based evaluators, and LLM-judge evaluators for quality.
- **Post-deployment:** AgentCore online evaluation sampling a percentage of production traces, with CloudWatch alarms on score drops.
- **For earned autonomy**, eval and online-eval scores plus human approval and override rates per operation type are natural promotion and demotion signals. pass^k is the better metric for "safe to run unattended." Anthropic's warning about rigid step-order grading suggests using `InOrder` or `AnyOrder` trajectory matching except for safety-critical orderings.
- Human approval decisions (approve, reject, edit) captured at task-token gates are high-value labelled data. They can feed the golden dataset and calibrate LLM judges.

### Gaps
- I could not get the full list of AgentCore built-in evaluator names from the docs page; only Helpfulness and Correctness are confirmed. Names like GoalSuccessRate and ToolSelectionAccuracy are unverified.
- The CI/CD GitHub Actions and DeepEval playbook blog bodies could not be retrieved.
- I did not verify current support details for promptfoo, Arize Phoenix or DeepEval with Bedrock beyond the AWS playbook title.
- Not covered in depth: AgentCore "Optimization" and the "agent performance loop" (preview, seen in search results).

## Q4. Production observability

### Takeaway
The AWS-native stack is AgentCore Observability on CloudWatch GenAI Observability (preview Jul 2025, GA Oct 13, 2025). It is OpenTelemetry-based via ADOT, uses a session → trace → span hierarchy, aligns with OTel GenAI semantic conventions (`gen_ai.*`), works for agents hosted outside AgentCore Runtime, and surfaces AgentCore Evaluations scores. Step Functions execution history plus CloudWatch Logs provides the deterministic-workflow audit trail. As of June 2026, the AgentCore step also reports token usage and duration with links to agent-turn traces.

### Cited Findings
- CloudWatch generative AI observability launched in preview in July 2025 and became GA on Oct 13, 2025. It is compatible with Strands, LangChain and LangGraph and covers AgentCore agents. — [AWS What's New 2025-07 preview](https://aws.amazon.com/about-aws/whats-new/2025/07/amazon-cloudwatch-generative-ai-observability-preview); [AWS What's New 2025-10 GA](https://aws.amazon.com/about-aws/whats-new/2025/10/generative-ai-observability-amazon-cloudwatch); [CloudWatch docs: GenAI observability](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/GenAI-observability.html)
- AgentCore observability model:
  - Hierarchy: a session contains traces (discrete interactions), and traces contain hierarchical spans.
  - Spans are stored at `/aws/spans/default`, or in the agent's own log group via `UNIFIED_TRACES_DESTINATION_ENABLED=true`.
  - Requires a one-time CloudWatch Transaction Search enablement and the ADOT SDK.
  - Frameworks other than Strands, LangChain and CrewAI may need extra code to emit GenAI semantic-convention telemetry.
  - Agents hosted on EC2, EKS or Lambda can get the same metrics, traces and dashboards.

  — [AgentCore docs: Observability telemetry](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-telemetry.html); [AgentCore docs: Configure observability](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-configure.html); [AgentCore docs: Telemetry setup](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/supported-frameworks-telemetry.html); [AWS ML Blog: trustworthy agents with AgentCore Observability](https://aws.amazon.com/blogs/machine-learning/build-trustworthy-ai-agents-with-amazon-bedrock-agentcore-observability)
- Third-party backends can consume AgentCore telemetry; for example, Grafana Cloud documents an AgentCore integration. — [Grafana docs](https://grafana.com/docs/grafana-cloud/observe-and-act/agent-observability/integrations/monitor-agents-on-amazon-bedrock-agentcore.md)
- The Step Functions to AgentCore step (June 2026) shows agent input, output, token usage and duration in execution history, with links to agent-turn details in CloudWatch. — [AWS What's New 2026-06](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-step-functions-agentcore)
- For HITL audit, Step Functions emits execution history to CloudWatch Logs when logging is enabled. Augment it with approval-app logs (reviewer identity, rationale) and AgentCore Observability traces for a complete record. — [WA Agentic AI Lens AGENTSEC04-BP02](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentsec04-bp02.html)
- The Security Scoping Matrix calls for "tamper-evident logs of agent reasoning" as autonomy rises, and for behavioral monitoring and anomaly detection at Scope 3 and above. — [AWS Agentic AI Security Scoping Matrix](https://aws.amazon.com/ai/security/agentic-ai-scoping-matrix/)
- The open-source alternative is Langfuse for traces, evals, prompt management and metrics with Bedrock agents. — [AWS ML Blog: Ragas and LLM-as-a-judge](https://aws.amazon.com/blogs/machine-learning/evaluate-amazon-bedrock-agents-with-ragas-and-llm-as-a-judge)

### Inferences
- Use a single correlation ID across the stack: the Step Functions execution ARN, propagated as the AgentCore session ID and as an OTel trace attribute. That joins workflow state, agent spans, eval scores and approval records, and makes debugging "why did this step do X" a single query.
- What to log per step:
  - prompt or system-prompt version
  - model ID
  - tool calls with arguments and results
  - token counts and cost
  - latency
  - the risk-tier decision
  - approval outcome and reviewer
  - the decision-context artifact (S3 key and hash)
  - eval scores

  Much of this comes from GenAI semantic conventions and the AgentCore span model; the remainder (tier, approval, hash) are custom attributes.

### Gaps
- I did not fetch the OpenTelemetry GenAI semantic conventions spec itself. Attribute names and stability status (still "Development" or experimental as of 2025) are unverified here.
- I did not research X-Ray specifics. CloudWatch Transaction Search and the spans log group appear to be the current path.
- No practitioner write-up on debugging agent failures in production on AWS was found in this round.

## Q5. Reliability patterns: idempotency, retries, DLQs, timeouts, kill switches, rollout

### Takeaway
AWS's agent-specific reliability guidance centers on:
- AgentCore Runtime immutable versions and pinned endpoints.
- Weighted canary or blue/green routing with eval-based promotion gates.
- CloudWatch-alarm-driven automated rollback to a designated baseline.
- Rollback drills.
- Step Functions retry, catch and timeout primitives.
- "Effective shut-off switches" for supervised autonomy.

I found no AWS-specific guidance on shadow-mode deployment for agents.

### Cited Findings
- AgentCore Runtime versioning:
  - Every update creates an immutable, self-contained version.
  - The DEFAULT endpoint tracks the latest version.
  - Named endpoints, such as prod, stay pinned until explicitly updated.
  - Rollback means repointing the endpoint to a prior version.

  — [AgentCore docs: Runtime versioning and endpoints](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/agent-runtime-versioning.html)
- The Agentic AI Lens recommends:
  - Endpoint-based weighted routing starting at 5-10% traffic for new behavioral versions, with automated promotion gates.
  - Rollback that restores the designated baseline, not merely the last change.

  — [WA Agentic AI Lens AGENTOPS02-BP03](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentops02-bp03.html) (via search summary)
- AGENTOPS03-BP02 says:
  - CloudWatch alarms on quality metrics trigger automated rollback, and "the same alarms that run during staged rollout double as rollback triggers."
  - Deliberately trigger a rollback during pipeline validation; an unexercised rollback is an anti-pattern.
  - Tag all artifacts with the pipeline run ID.
  - Use IaC (CDK or CloudFormation).

  — [WA Agentic AI Lens AGENTOPS03-BP02](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentops03-bp02.html)
- The Security Scoping Matrix asks for "effective shut-off switches" at Scope 3 and "automated containment" and circuit breakers at Scope 4. — [AWS Agentic AI Security Scoping Matrix](https://aws.amazon.com/ai/security/agentic-ai-scoping-matrix/)
- Step Functions timeouts:
  - `TimeoutSeconds` is enforced by Step Functions and raises `States.Timeout`.
  - Request Response tasks have a default timeout.
  - `.sync` tasks that are aborted may keep running in the downstream service ("best-effort" cancel).
  - Rule-based orchestration provides built-in error handling, retries and parallelism.

  — [Step Functions docs: integration patterns](https://docs.aws.amazon.com/step-functions/latest/dg/connect-to-resource.html); [AWS PG: Orchestration models](https://docs.aws.amazon.com/prescriptive-guidance/latest/agentic-ai-serverless/orchestration-models.html)
- Anthropic recommends stopping conditions such as maximum iterations for agent loops. OpenAI recommends failure thresholds (a retry limit) that trigger human escalation. — [Anthropic](https://www.anthropic.com/engineering/building-effective-agents); [OpenAI guide PDF](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf)
- Third-party Harness documents canary deployments for AgentCore, noting that weighted traffic shifting requires an AgentCore Gateway in its setup. — [Harness docs](https://developer.harness.io/docs/continuous-delivery/ai-agent-deployments/aws-agent-core/canary-deployment)

### Inferences
- **Kill switch in the proposed design:**
  - A feature flag (for example, AppConfig or SSM Parameter) read by a Choice state before each agent step. It can force all steps to "propose-only" (Scope 2) or halt them.
  - A pinned-endpoint rollback for agent versions.
  - `StopExecution` for in-flight runs.
- **Idempotency:** agent tool side effects should be performed by deterministic Step Functions tasks or tools that take an idempotency key, for example derived from the execution ARN plus the state name. This makes retries and approval re-sends safe, because Step Functions retries and at-least-once callbacks can re-invoke. This is standard serverless practice; no agent-specific AWS source was fetched for it.
- **Shadow mode:** run a new agent version on mirrored inputs in a parallel branch or separate execution whose outputs are only logged and evaluated, never executed. This is a natural fit for the Step Functions outer loop, using Parallel or Map states. It is also a good way to build evidence before granting a higher autonomy level.

### Gaps
- No AWS source found on shadow-mode deployment for agents.
- No agent-specific AWS guidance fetched on DLQs or idempotency keys. General Step Functions and Lambda retry, backoff and DLQ documentation applies but was not fetched this round. Do not cite specific defaults (for example, `BackoffRate`, `MaxAttempts`) without checking the docs.
- The AGENTOPS02-BP03 page was seen only via search summary (5-10% canary, baseline rollback); I did not read the full text.
