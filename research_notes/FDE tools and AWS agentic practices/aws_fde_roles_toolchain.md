# AWS Forward-Deployed / Customer-Embedded Engineering Roles and Toolchain (2025-2026)

Research date: 2026-12-09. Source-quality note: amazon.jobs pages now 301-redirect to atoz.amazon and could not be fetched directly; job details below come from the AnitaB.org mirror of Amazon postings (which reproduces amazon.jobs text but often omits the qualifications block) plus search-result snippets of amazon.jobs pages. Snippet-only claims are flagged.

## 1. What current AWS job postings say (FDE, GenAI Innovation Center, ProServe, specialist SAs)

### Takeaway
AWS now has a formal "AWS Forward Deployed Engineering" organization (launched June 30, 2026, $1B), and its postings describe a senior SDE-calibre builder who embeds with strategic customers and owns multi-agent systems in production: orchestration, retrieval, evals, guardrails, CI/CD, rollback and observability. Individual postings name few specific services. The most concrete service, framework and certification signals come from Innovation Center Deep Learning Architect postings (Bedrock, SageMaker), ProServe preferred qualifications (Professional-level AWS certs, Python, Terraform, LangChain and vector stores) and AWS's own exam and learning-plan scopes (see section 5).

### Cited Findings
**AWS Forward Deployed Engineer (new org, 2026)**
- "Senior Forward Deployed Engineer, AWS Forward Deployed Engineering," Boston, posted Nov 19, 2026 (amazon.jobs ID 10604852). The engineer embeds with a strategic enterprise customer to "design, build, deploy, and run AI-powered production systems." The posting combines "the technical rigor of an AWS SDE" with urgency and ownership, and specifies 30–50% travel. — [AnitaB mirror of Amazon posting](https://jobs.anitab.org/companies/amazon-3-60ad394d-c673-4474-9694-344b0cae748f/jobs/100236798-senior-forward-deployed-engineer-aws-forward-deployed-engineering)
- Responsibilities in that posting:
  - build orchestration layers for multi-agent systems, retrieval pipelines, workflow automation and decision intelligence
  - integrate foundation models with customer data sources while optimizing for latency, reliability, observability, cost and security
  - own production: monitoring, evaluations, guardrails, testing, CI/CD, rollback and resiliency
  - codify reusable patterns and reference architectures that feed back into AWS
  — [AnitaB mirror](https://jobs.anitab.org/companies/amazon-3-60ad394d-c673-4474-9694-344b0cae748f/jobs/100236798-senior-forward-deployed-engineer-aws-forward-deployed-engineering)
- The mirror did not show the basic or preferred qualifications. No specific AWS services, languages or certifications were visible on the mirrored page. — [AnitaB mirror](https://jobs.anitab.org/companies/amazon-3-60ad394d-c673-4474-9694-344b0cae748f/jobs/100236798-senior-forward-deployed-engineer-aws-forward-deployed-engineering)
- A separate internal-facing role exists: "Forward Deployed Engineer, Content, Brand Technology and Applied AI" (AWS Marketing). It embeds with PMs and marketing teams to make workflows AI-first and asks for experience in a forward deployed, solutions PM or field PM role. It is no longer accepting applications (search snippet). — [amazon.jobs](https://www.amazon.jobs/en/jobs/10459090/forward-deployed-engineer-content-brand-technology-and-applied-ai)
- On the AWS FDE program page, FDE engineers are said to come from the AWS service teams that built Amazon Bedrock AgentCore, Kiro, AWS Quick, AWS Transform, Amazon Connect, AWS Security Hub and "AWS Context." Teams are led by an AWS product lead and a tech lead and can include FDEs, scientists, and security, design, model-customization and industry specialists. — [AWS FDE / Innovation Center page](https://aws.amazon.com/generative-ai/innovation-center)
- A third-party jobs aggregator describes pods of 5–6 engineers on roughly 45-day engagements. Channel Insider reports teams of 4–6 professionals. AWS's own page confirms the 45-day sprints. — [Exponent (third-party)](https://www.tryexponent.com/jobs/fde/aws); [Channel Insider](https://www.channelinsider.com/ai/building-channel-revenue/aws-forward-deployed-engineers-ai-partners/); [AWS FDE page](https://aws.amazon.com/generative-ai/innovation-center)

**GenAI Innovation Center: Deep Learning Architect (postings span 2023–2025, some likely older)**
- The postings expect DLAs to use Amazon Bedrock and Amazon SageMaker to label data and to build, train, tune and deploy models. One posting asks for experience building GenAI applications on AWS with Bedrock and SageMaker. Others ask for hands-on experience with Transformers, CNNs and RNNs/LSTMs, an MS or PhD in CS (basic in some postings, preferred in others), and communication with executive and non-technical audiences (search snippets). — [amazon.jobs 2778531](https://amazon.jobs/en/jobs/2778531/deep-learning-architect-aws-generative-ai-innovation-center); [amazon.jobs 3016022](https://www.amazon.jobs/en/jobs/3016022/deep-learning-architect-generative-ai-innovation-center); [amazon.jobs 2834746 (Senior)](https://amazon.jobs/en/jobs/2834746/senior-deep-learning-architect-generative-ai-innovation-center)
- Experience bars vary by posting. One asks for 1+ year of cloud experience and 1+ year deploying ML. Bengaluru and Korea postings ask for 5+ years. Some older postings list dated frameworks (MXNet, Caffe, Theano), so treat them as legacy. — [search snippets of amazon.jobs DLA postings](https://amazon.jobs/en/jobs/2667580/deep-learning-architect-aws-generative-ai-innovation-center)

**AWS Professional Services (ProServe) Delivery Consultants (2026)**
- "Senior Delivery Consultant AI - Enterprises, AWS Professional Services," London, posted Oct 28, 2026 (closed). Responsibilities:
  - translate use cases into well-scoped AI solutions with success criteria
  - design and build production AI systems on AWS covering application, data, integration, security and operations
  - choose among traditional ML, LLMs, retrieval, fine-tuning or continued pre-training, tool use and agentic workflows
  - set up evaluation and responsible-AI controls covering quality, safety, privacy, security, latency, reliability and cost
  - integrate into customer and partner workflows, then hand over with documentation and knowledge transfer
  - "Use AI-assisted development practices" and contribute reusable assets

  No specific services were named on the mirrored page. — [AnitaB mirror](https://jobs.anitab.org/companies/amazon-3-60ad394d-c673-4474-9694-344b0cae748f/jobs/98298757-senior-delivery-consultant-ai-enterprises-aws-professional-services)
- "Sr. Delivery Consultant - GenAI/ML & Data Science, Professional Services, AWS Industries," Seattle, posted Oct 28, 2026: "Designing, implementing, and building complex, scalable, and secure GenAI and ML applications and models built on AWS," acting as a trusted advisor and creating reusable artifacts. — [AnitaB mirror](https://jobs.anitab.org/companies/amazon-3-60ad394d-c673-4474-9694-344b0cae748f/jobs/98299508-sr-delivery-consultant-genai-ml-data-science-professional-services-aws-industries)
- Qualifications across ProServe GenAI postings (search snippets, not full pages):
  - 4+ years hosting and deploying GenAI/ML solutions (Senior DC)
  - preferred "AWS Professional level certification"
  - Terraform and Python-style automation and scripting
  - "experience building applications using Generative AI tools and technologies (LLMs, Vector Stores, Orchestrators such as LangChain, Prompt Engineering)"
  - Customer-Experience variants name Amazon Connect, Amazon Bedrock and Amazon Lex

  — [amazon.jobs 2917583](https://amazon.jobs/en/jobs/2917583/senior-delivery-consultant-genai-ml-aws-industries); [amazon.jobs 2929611](https://amazon.jobs/de/jobs/2929611/delivery-consultant-genai-ml-aws-industries); [Senior DC – CX AI Agents](https://jobs.anitab.org/companies/amazon-3-60ad394d-c673-4474-9694-344b0cae748f/jobs/79673124-senior-delivery-consultant-customer-experience-ai-agents-and-conversational-ai)

**Specialist SAs (Bedrock GTM / agentic)**
- A "Sr. Specialist Solutions Architect - GenAI, Amazon Bedrock GTM" posting exists (ID 2934922), but its page redirected and could not be read. — [amazon.jobs 2934922](https://amazon.jobs/jobs/2934922)
- A mirrored listing describes a Specialist SA who is the "Subject Matter Expert (SME) for helping customers in designing solutions that leverage our agentic AI services for software developers." This is likely the Kiro / Q Developer area, but that is an inference. — [abilitylinks mirror](https://abilitylinks.org/jobs/601822489/apply)

**Partner-side "FDE on AWS" postings (for comparison)**
- Deloitte's "Forward Deployed Engineer – AWS" (AI & Data) roles ask for hands-on experience with "Amazon Bedrock, Bedrock Agents, Knowledge Bases, Guardrails" and for rapidly prototyping GenAI solutions side by side with client teams (search snippets). — [TheLadders – Deloitte FDE AWS](https://www.theladders.com/job/forward-deployed-engineer-aws-deloitte-austin-tx_86448629)

### Inferences
- The FDE job text leans toward software engineering (SDE bar, production ownership, CI/CD, rollback) rather than data science. A portfolio that shows production engineering around agents is likely to signal more than a novel model: IaC, evals, guardrails, observability, cost tracking and a runbook.
- Because FDE engineers come from the AgentCore, Kiro, Transform and Quick teams, a portfolio built on AgentCore with Kiro-driven development is the closest match to how AWS's own FDEs work.
- Older Innovation Center DLA postings put more weight on SageMaker and model training. The 2026 FDE and ProServe postings put more weight on agentic workflows, evaluations and handover.

### Gaps
- Full basic and preferred qualification lists for the 2026 AWS FDE postings could not be retrieved (amazon.jobs redirects; the mirror omits them). It is unconfirmed whether they name specific languages (Python/TypeScript), services or certifications.
- No full text was retrieved for a 2025–2026 "Agentic AI Specialist SA" or "AgentCore Specialist SA" posting.
- The GenAI Innovation Center Applied Scientist postings were not reviewed in detail.

## 2. AWS services most common in GenAI/agentic engagements and reference architectures

### Takeaway
The best primary signal for AWS's canonical GenAI/agentic stack is the in-scope service list of the AWS Certified Generative AI Developer – Professional exam. It centers on Bedrock (plus AgentCore, Knowledge Bases, Prompt Management and Flows), Lambda, Step Functions, EventBridge, ECS/EKS/Fargate, DynamoDB, Aurora, OpenSearch, API Gateway, Cognito, IAM, KMS, Secrets Manager, CloudWatch, X-Ray, CDK, CloudFormation, Q Developer and Kiro. AWS's FDE program adds AgentCore, Kiro, AWS Transform and AWS Quick as the products its engineers come from.

### Cited Findings
- AIP-C01 in-scope services include:
  - **ML:** Amazon Bedrock, Bedrock AgentCore, Bedrock Knowledge Bases, Bedrock Prompt Management, Bedrock Prompt Flows, SageMaker AI (Clarify, JumpStart, Model Monitor, Model Registry, Unified Studio), Amazon Q Business, Q Developer, Amazon Quick, Kendra, Lex, Comprehend, Textract, Titan, A2I
  - **App integration:** EventBridge, SNS, SQS, Step Functions, AppConfig, AppFlow
  - **Compute:** Lambda, EC2, App Runner
  - **Containers:** ECS, EKS, Fargate, ECR
  - **Database:** Aurora, DynamoDB (and Streams), ElastiCache, Neptune, DocumentDB, RDS
  - **Analytics:** OpenSearch Service, Glue, Athena, Kinesis, MSK
  - **Developer tools:** CDK, CloudFormation, CodePipeline, CodeBuild, CodeDeploy, Kiro, X-Ray
  - **Networking:** API Gateway, AppSync, CloudFront, PrivateLink, VPC
  - **Security:** Cognito, IAM, IAM Identity Center, KMS, Secrets Manager, Macie, WAF, Encryption SDK
  - **Management:** CloudWatch (Logs, Synthetics), CloudTrail, Cost Explorer, Cost Anomaly Detection, Managed Grafana, Well-Architected Tool
  - **Customer engagement:** Amazon Connect

  — [AWS AIP-C01 In-Scope Services](https://docs.aws.amazon.com/aws-certification/latest/ai-professional-01/aip-01-in-scope-services.html)
- Amazon S3 Vectors is **not** in the AIP-C01 in-scope list. Storage items listed are S3, S3 Intelligent-Tiering, Lifecycle, CRR, EBS and EFS. — [AWS AIP-C01 In-Scope Services](https://docs.aws.amazon.com/aws-certification/latest/ai-professional-01/aip-01-in-scope-services.html)
- The AWS FDE program says customers keep "the living context of your business, the workbench, the runtime with guardrails and evaluation, the AI control tower," all running "in your AWS account on managed AWS services." AgentCore, Kiro and AWS Transform are named only as the products FDE engineers built, not as guaranteed components of every delivery. — [AWS FDE page](https://aws.amazon.com/generative-ai/innovation-center)
- The June 2026 AWS FDE announcement says FDEs deploy "a semantic layer into the customer's own AWS account that publishes a governed, versioned knowledge graph." — [About Amazon, AWS $1B FDE](https://aboutamazon.com/news/aws/aws-1-billion-forward-deployed-ai-engineers)
- re:Invent 2025 (Nov 30–Dec 4, 2025) launched:
  - AgentCore **Policy** (natural-language boundaries on agent actions) and AgentCore **Evaluations** (13 built-in evaluators), both in **preview** at launch
  - frontier agents: the Kiro autonomous agent, AWS Security Agent and AWS DevOps Agent
  - a Strands Agents TypeScript SDK and an edge SDK, plus Strands Agents Evaluations
  - Nova Forge ("open training" custom-model program)

  — [AWS News Blog – Top announcements re:Invent 2025](https://aws.amazon.com/blogs/aws/top-announcements-of-aws-reinvent-2025); [Constellation Research](https://www.constellationr.com/index%2ephp/insights/news/aws-adds-ai-agent-policy-evaluation-tools-amazon-bedrock-agentcore); [About Amazon re:Invent 2025 recap](https://www.aboutamazon.com/news/aws/aws-re-invent-2025-ai-news-updates)
- AWS's partner Agentic AI Technical Learning Plan covers Strands, LangGraph and CrewAI, MCP and A2A protocols, plus observability and governance. — [APN Blog – Agentic AI technical learning plan](https://aws.amazon.com/blogs/apn/introducing-the-agentic-ai-technical-learning-plan-in-aws-skill-builder)
- AWS added Agentic AI categories to the AWS AI Competency for partners (Nov 2025). — [AWS What's New](https://aws.amazon.com/about-aws/whats-new/2025/11/aws-ai-competency-agentic-ai-categories)

### Inferences
- A credible 2026 AWS agentic portfolio stack:
  - **Models:** Bedrock (Claude or Nova)
  - **Agent framework:** Strands Agents (AWS's own) or LangGraph
  - **Runtime:** AgentCore Runtime, Gateway, Memory, Identity and Observability
  - **Retrieval:** Bedrock Knowledge Bases (OpenSearch Serverless, Aurora pgvector or S3 Vectors as the store)
  - **Safety:** Bedrock Guardrails
  - **Workflows:** Step Functions/EventBridge for deterministic steps, Lambda for tools
  - **State:** DynamoDB
  - **Front door:** API Gateway + Cognito
  - **Security:** IAM least privilege, KMS, Secrets Manager
  - **Observability:** CloudWatch + X-Ray/OTel
  - **IaC:** CDK
  - **Development:** Kiro (spec-driven)

  This matches the exam scope and the FDE program's product lineage.
- The "evals + guardrails + control tower + cost tracking" language in the FDE materials means a portfolio should visibly include an evaluation harness (AgentCore Evaluations or Strands Evals) and cost dashboards, not just a working agent.

### Gaps
- The GA dates of AgentCore (overall) and S3 Vectors, and whether AgentCore Policy and Evaluations have reached GA by Dec 2026, were not verified in this session. Another researcher covers AgentCore detail. Treat any GA claims as needing confirmation.
- No AWS source was found that publishes frequency counts of services across Innovation Center engagements. The "most common" ranking is inferred from exam scope and program materials.
- The AWS FDE page's "AWS Context" service name was not independently verified.

## 3. AWS delivery methodologies with customers

### Takeaway
By late 2026 AWS's flagship customer-embedded delivery model is the **AWS FDE 45-day sprint**, run under the **AI-Driven Development Lifecycle (AI-DLC)** with quality gates. It is fixed-price, billed through the AWS account, has no SOW, and ends with a handover so the customer operates the system. It builds on the older GenAI Innovation Center model (discovery workshop → data/ROI check → PoC → production). Working Backwards and EBA remain in use as customer-facing methods, mainly in Innovation Center and EBA engagements.

### Cited Findings
**AWS FDE sprint model (2026)**
- Engagements run in 45-day sprints following AI-DLC, "with a quality gate at each phase." Larger use cases span multiple sprints. — [AWS FDE page](https://aws.amazon.com/generative-ai/innovation-center)
- The four steps:
  1. **Before the sprint:** "discovery agents" map systems, data and business rules into a draft spec (outcome, approach, price), and "readiness agents" assess data, access and systems.
  2. **Build and test:** AWS FDEs, customer engineers and "agent crews" build from proven accelerators in short feedback loops.
  3. **Deploy:** the system is adapted to the customer environment with monitoring, evals and cost tracking, plus a single view of all agents for leaders.
  4. **Extend:** the FDE steps back and the customer's team continues building.

  — [AWS FDE page](https://aws.amazon.com/generative-ai/innovation-center)
- Commercials: "Each sprint has a set price based on the team's location," sold under FDE Terms with no SOW to negotiate and billed through the customer's AWS account. — [AWS FDE page](https://aws.amazon.com/generative-ai/innovation-center)
- The FDE program is jointly staffed with OpenAI: per the FAQ, FDEs come from AWS, OpenAI and "OpenAI Deployment Company." — [AWS FDE page](https://aws.amazon.com/generative-ai/innovation-center)
- AWS FDE launched June 30, 2026 at AWS Summit Washington DC with a $1B investment. It expanded to 15 countries on Nov 17, 2026. It is led by Francessca Vasquez, VP of Frontier AI Engineering and Services. Customers move "from observers to co-builders to autonomous operators" and receive deployed systems, runbooks, architecture docs and trained internal champions. Deployments are structured around business results, not billable hours. — [About Amazon](https://aboutamazon.com/news/aws/aws-1-billion-forward-deployed-ai-engineers); [SiliconANGLE](https://siliconangle.com/2026/06/30/aws-launches-forward-deployed-engineering-team-speed-enterprise-agentic-ai-adoption/); [TechCrunch](https://techcrunch.com/2026/06/30/amazon-launches-new-1-billion-fde-org-following-openai-and-anthropic)
- Named FDE customers: Allen Institute, Cox Automotive, NBA, Ricoh, Southwest Airlines and NFL. The NFL CIO said it went "into production in just weeks." — [About Amazon](https://aboutamazon.com/news/aws/aws-1-billion-forward-deployed-ai-engineers)
- AWS describes FDE as "an extension of core engineering not a separate consulting unit" and as "agentic-first" (via search snippet of coverage). — [The New Stack](https://thenewstack.io/aws-forward-deployed-engineering)

**AI-DLC (AWS methodology, 2025)**
- AI-DLC has three phases:
  - **Inception:** "Mob Elaboration," in which AI turns business intent into requirements, stories and units and the whole team validates them
  - **Construction:** "Mob Construction," in which AI proposes architecture, domain models, code and tests and the team clarifies decisions
  - **Operations:** AI-assisted deployment, IaC and monitoring, with approval controls on high-impact actions

  AWS describes it as a methodology rather than a service, supported by tools such as Kiro and Amazon Q Developer. AWS later open-sourced "adaptive workflows" for AI-DLC. — [AWS DevOps Blog – AI-DLC](https://aws.amazon.com/blogs/devops/ai-driven-development-life-cycle); [AWS DevOps Blog – open-sourcing AI-DLC workflows](https://aws.amazon.com/jp/blogs/devops/open-sourcing-adaptive-workflows-for-ai-driven-development-life-cycle-ai-dlc/); [AWS DevOps Blog – AI-DLC with Q Developer](https://aws.amazon.com/es/blogs/devops/building-with-ai-dlc-using-amazon-q-developer/)

**GenAI Innovation Center model (2023–2025)**
- Projects start with an hours-long discovery workshop bringing together data stewards, business leaders and technologists. A data quality and ROI check follows, then change management and adoption work. Early projects took 6–8 weeks to reach production; by 2025 some took as little as 45 days. The Center has served more than 1,000 customers in about 2.5 years, and more than 65% of 2025 projects reached production. At Cox Automotive, 57+ agentic ideas were considered and 20 reached production. — [Fortune, Dec 19, 2025](https://fortune.com/2025/12/19/amazon-aws-innovation-lab-aiq/)
- Production-rate figures conflict: an AWS page snippet said 73% of 2025 initiatives moved from PoC to production; Fortune says more than 65%; an AWS exec in GeekWire (2025) cited more than 50% with an 80% target. — [AWS Innovation Center (search snippet)](https://aws.amazon.com/ml-solutions-lab/?c=ml&sec=rsc); [Fortune](https://fortune.com/2025/12/19/amazon-aws-innovation-lab-aiq/); [GeekWire 2025](https://www.geekwire.com/2025/amazon-gives-100m-boost-to-aws-generative-ai-innovation-center-betting-on-agentic-ai/)
- AWS added $100M to the Innovation Center in 2025 with an agentic focus. — [GeekWire](https://www.geekwire.com/2025/amazon-gives-100m-boost-to-aws-generative-ai-innovation-center-betting-on-agentic-ai/)
- The Innovation Center launched a "Partner Agent Factory," a co-innovation program that publishes production-ready agents and tools to AWS Marketplace after evaluation. — [APN Blog](https://aws.amazon.com/blogs/apn/aws-generative-ai-innovation-center-launches-partner-agent-factory)

**EBA and Working Backwards**
- A GenAI EBA offering (AWS Marketplace listing) is a cross-functional engagement with an immersive, hands-on build sprint on Amazon Bedrock. Deliverables are a production-ready use case, a prioritized backlog and reusable integration patterns. — [AWS Marketplace – GenAI EBA listing](https://aws.amazon.com/marketplace/pp/prodview-4i36fw3n6rfhq)
- Parameta Solutions said its EBA exposed teams to AWS ways of working, including "Working Backwards." — [AWS case study – Parameta](https://aws.amazon.com/solutions/case-studies/parameta-solutions-case-study)
- Partner-run third-party GenAI workshops typically run 6–8 weeks from discovery to a working PoC plus a production roadmap. — [AWS Marketplace listing (third-party)](https://aws.amazon.com/marketplace/pp/prodview-rdvz6pmeimdby)

### Inferences
- For a portfolio, packaging the project like an FDE sprint artifact signals fluency in AWS's current delivery model. Useful pieces: a 1-page Working Backwards PR/FAQ, a spec (Kiro-style requirements/design/tasks), an eval report with quality gates, a cost-tracking view, and a handover runbook.
- The shift from billable SOW consulting (ProServe) to fixed-price 45-day outcome sprints (FDE) means "time-to-production" and "customer self-sufficiency" are the metrics to showcase.

### Gaps
- No primary AWS source was found that describes PR/FAQ as a formal deliverable of GenAI EBAs or Innovation Center engagements.
- MAP (Migration Acceleration Program) and Well-Architected reviews were not researched in depth. The Well-Architected Tool is in AIP-C01 scope, but no source was found tying the GenAI Lens to FDE sprints.
- AWS Prescriptive Guidance agentic patterns were not reviewed in this session.
- How the GenAI Innovation Center and the FDE org relate (merged, renamed, or parallel) is unclear. The URL aws.amazon.com/generative-ai/innovation-center now serves the "AWS Forward Deployed Engineering" page, which suggests the Innovation Center's customer-facing offer was rebranded or absorbed. This is unconfirmed.

## 4. Prototype → production lessons from Innovation Center case studies and re:Invent 2025

### Takeaway
AWS's public material says the bottleneck is production readiness, not prototyping. The recurring ingredients are: data and access readiness up front, evaluations and guardrails as gates, governance across many agents (a "control tower" or single control plane), cost tracking, and change management and adoption. At re:Invent 2025 AWS shipped AgentCore Policy and Evaluations (preview) and frontier agents aimed at exactly this gap.

### Cited Findings
- **Samsung Life Insurance:** four affiliates that had built separate AI point solutions moved onto one governed agentic platform with a single control plane and built-in compliance, built in 45 days. — [AWS FDE page](https://aws.amazon.com/generative-ai/innovation-center)
- **Rio Tinto Iron Ore:** agents mapped a 30-year-old Oracle system (more than 5,000 tables, 140 apps) in weeks, and Rio Tinto's teams validated the results. — [AWS FDE page](https://aws.amazon.com/generative-ai/innovation-center)
- **Marsh:** AWS FDEs rebuilt core workflows with agentic AI inside Marsh's environment, alongside Oliver Wyman specialists. — [AWS FDE page](https://aws.amazon.com/generative-ai/innovation-center)
- Low adoption erodes ROI, so Innovation Center projects include a change-management "discipline" phase after the build. — [Fortune](https://fortune.com/2025/12/19/amazon-aws-innovation-lab-aiq/)
- re:Invent 2025 AgentCore Policy (natural-language action boundaries) and Evaluations (13 built-in evaluators covering correctness, helpfulness and safety) are both preview. — [Constellation Research](https://www.constellationr.com/index%2ephp/insights/news/aws-adds-ai-agent-policy-evaluation-tools-amazon-bedrock-agentcore); [AWS News Blog](https://aws.amazon.com/blogs/aws/top-announcements-of-aws-reinvent-2025)
- AWS says its re:Invent 2025 frontier agents (Kiro autonomous agent, Security Agent, DevOps Agent) can work for hours or days without intervention. — [AWS News Blog](https://aws.amazon.com/blogs/aws/top-announcements-of-aws-reinvent-2025)
- AWS partner FDE training (Oct 2026) has three pathways: grounding agents in enterprise data; orchestrating agents across tools and workflows; and proving reliability through evaluation, observability, security controls and human oversight. Hands-on assessments earn credentials. — [Channel Insider](https://www.channelinsider.com/ai/building-channel-revenue/aws-forward-deployed-engineers-ai-partners/)

### Inferences
- The three partner-FDE pathways (data grounding, orchestration, reliability proof) are a ready-made rubric for structuring a portfolio project and its README.
- Case studies stress legacy-system understanding (Rio Tinto) and multi-agent governance (Samsung Life). A portfolio that touches an existing system (e.g., a legacy DB or API via an AgentCore Gateway/MCP tool) plus centralized observability would mirror real engagements.

### Gaps
- No specific re:Invent 2025 breakout session recaps (e.g., session codes on Innovation Center prototype-to-production) were retrieved.
- The public case studies on the FDE page do not name the AWS services used.

## 5. Most relevant AWS certifications

### Takeaway
The **AWS Certified Generative AI Developer – Professional (AIP-C01)** maps most directly to FDE-style work. Its scope explicitly includes agentic AI, Bedrock AgentCore, Knowledge Bases, guardrails/governance, evaluation and IaC. ProServe postings prefer "AWS Professional level certification," and the Solutions Architect – Professional exam (reportedly SAP-C03) now adds AgentCore-based agent architecture.

### Cited Findings
- **AIP-C01 format and audience:** it validates integrating FMs into applications and business workflows, covering vector stores, RAG, knowledge bases, prompt engineering and management, "Implement agentic AI solutions," cost and performance optimization, security, governance and responsible AI, troubleshooting and monitoring, and FM evaluation. The target candidate has 2+ years building production apps on AWS or open source and 1 year of hands-on GenAI. The exam has 65 scored + 10 unscored questions, is scaled 100–1,000 and requires 750 to pass. Out of scope: model development and training, advanced ML, and data and feature engineering. — [AWS AIP-C01 exam guide](https://docs.aws.amazon.com/aws-certification/latest/ai-professional-01/ai-professional-01.html)
- **AIP-C01 domains:** D1 FM Integration, Data Management & Compliance (31%); D2 Implementation & Integration (26%); D3 AI Safety, Security & Governance (20%); D4 Operational Efficiency & Optimization (12%); D5 Testing, Validation & Troubleshooting (11%). — [AWS AIP-C01 exam guide](https://docs.aws.amazon.com/aws-certification/latest/ai-professional-01/ai-professional-01.html)
- **AIP-C01 recommended AWS knowledge:** compute, storage and networking; security and identity; IaC deployment tools; monitoring and observability; cost optimization. — [AWS AIP-C01 exam guide](https://docs.aws.amazon.com/aws-certification/latest/ai-professional-01/ai-professional-01.html)
- **AIP-C01 cost and duration:** third-party figures conflict (75 Qs/180 min/$300 vs 85 Qs/205 min). The official guide gives 65 scored + 10 unscored = 75 questions. — [Tutorials Dojo](https://tutorialsdojo.com/aws-certified-generative-ai-developer-professional-certification-aip-c01-exam-guide-and-aip-c01-exam-topics-list/); [AWS exam guide](https://docs.aws.amazon.com/aws-certification/latest/ai-professional-01/ai-professional-01.html)
- **SAP-C03:** the updated Solutions Architect – Professional exam reportedly adds AgentCore-based agent architecture topics, with GA delivery starting Nov 17, 2026 (search snippet of an AWS T&C blog). — [AWS Training & Certification Blog – Sept 2026 offerings](https://aws.amazon.com/blogs/training-and-certification/september-2026-new-offerings/)
- **Agentic AI microcredentials:** AWS offers "Agentic AI Demonstrated" microcredentials, hands-on assessments of implementing and troubleshooting AI solutions on AWS (search snippet; the article body could not be fetched). — [AWS T&C Blog – two new agentic AI microcredentials](https://aws.amazon.com/blogs/training-and-certification/prove-your-agentic-ai-skills-two-new-microcredentials-now-available/)
- **ProServe preference:** "AWS Professional level certification" is a preferred qualification in GenAI Delivery Consultant postings (search snippets). — [amazon.jobs 2917583](https://amazon.jobs/en/jobs/2917583/senior-delivery-consultant-genai-ml-aws-industries)

### Inferences
- Recommended order for an FDE-track job seeker:
  1. AIP-C01 (GenAI Developer – Pro), the single most aligned cert
  2. an agentic AI microcredential (hands-on proof)
  3. optionally Solutions Architect – Associate/Professional for breadth. ML Engineer – Associate matters more for SageMaker-heavy Innovation Center scientist and DLA roles than for FDE roles.

### Gaps
- The status of ML Engineer – Associate, AI Practitioner and ML Specialty (retirement) was not verified this session; the AWS T&C "expands AI certification portfolio" article body could not be fetched.
- Names and services of the two agentic microcredentials are unconfirmed.

## 6. How partner FDEs (Anthropic, OpenAI, consulting firms) deploy on AWS/Bedrock

### Takeaway
OpenAI is now formally embedded in AWS's own FDE program: per the FAQ, it is jointly staffed with FDEs from AWS, OpenAI and "OpenAI Deployment Company." Anthropic's route to AWS customers is Claude on Bedrock (AWS-operated), Claude Platform on AWS, and Claude Enterprise via AWS Marketplace, plus a self-hosted "Claude apps gateway" for governance. Consulting partners (Deloitte, Caylent) staff "FDE – AWS" roles built on Bedrock Agents, Knowledge Bases and Guardrails.

### Cited Findings
- The AWS FDE FAQ says AWS and OpenAI jointly staff the program, with FDEs from AWS, OpenAI and OpenAI Deployment Company. FDEs can apply OpenAI's cyber models in Amazon Bedrock for security workflows. — [AWS FDE page](https://aws.amazon.com/generative-ai/innovation-center)
- Claude on Bedrock is fully managed by AWS, and Anthropic personnel have no access to the inference infrastructure. There are three access paths: Bedrock API, Claude Platform on AWS, and Claude Enterprise via AWS Marketplace (billed through AWS). — [Anthropic – Advancing financial services with Claude on AWS (PDF)](https://resources.anthropic.com/hubfs/Advancing%20financial%20services%20with%20Claude%20on%20AWS.pdf?hsLang=en); [AWS Marketplace blog – Claude for Enterprise](https://aws.amazon.com/blogs/awsmarketplace/anthropics-claude-for-enterprise-now-available-in-aws-marketplace); [Claude on AWS](https://claude.com/partners/amazon-bedrock)
- The Anthropic "Claude apps gateway for AWS" is a self-hosted governance layer between Claude apps and Bedrock or Claude Platform on AWS (AWS ML Blog, ~Aug 2026). — [AWS ML Blog – Claude apps gateway](https://aws.amazon.com/blogs/machine-learning/deploying-anthropic-claude-apps-gateway-for-aws-for-enterprise-workloads/)
- Anthropic formed a team to grow its AWS business (April 2025). In May 2026 it set up an AI services company with Blackstone, Hellman & Friedman and Goldman Sachs to help mid-sized firms deploy Claude. — [TechCrunch 2025](https://techcrunch.com/2025/04/15/anthropic-forms-a-new-team-to-grow-its-aws-business); [TechCrunch 2026](https://techcrunch.com/2026/06/30/amazon-launches-new-1-billion-fde-org-following-openai-and-anthropic)
- Anthropic ran a webinar series "Enterprise transformation with Claude on AWS: three paths to production" (Sept 2026). — [Anthropic webinar](https://www.anthropic.com/webinars/enterprise-transformation-with-claude-on-aws-three-paths-to-production)
- Caylent (AWS partner) launched a dedicated Anthropic/Claude practice on Apr 28, 2026 (vendor press release). — [Caylent press](https://caylent.com/press/caylent-launches-dedicated-anthropic-practice-to-lead-enterprise-ai-transformation)
- Deloitte "Forward Deployed Engineer – AWS" postings require Bedrock, Bedrock Agents, Knowledge Bases and Guardrails, and rapid prototyping alongside client teams (search snippets). — [TheLadders – Deloitte](https://www.theladders.com/job/forward-deployed-engineer-aws-deloitte-mclean-va_87039649)
- AWS FDE engagements can be AWS-led, partner-led or joint. AWS is pushing partners from advisory and PoC work into outcome-tied implementation (Oct 2026). — [Channel Insider](https://www.channelinsider.com/ai/building-channel-revenue/aws-forward-deployed-engineers-ai-partners/)

### Inferences
- For a job seeker targeting AWS or AWS-partner FDE roles, building on Claude via Bedrock (with Bedrock Guardrails and AgentCore) covers both the AWS-native and the Anthropic-on-AWS deployment paths. Showing model-agnostic design (e.g., swapping in OpenAI models on Bedrock or Nova) aligns with the joint AWS/OpenAI FDE staffing.

### Gaps
- No source was found that details how Anthropic's own Applied AI / FDE engineers technically deploy into customer AWS accounts (e.g., reference architectures or IaC). Only access paths and the apps gateway were found.
- The exact structure of the AWS–OpenAI FDE arrangement and of "OpenAI Deployment Company" was not independently verified beyond the AWS FAQ text.
