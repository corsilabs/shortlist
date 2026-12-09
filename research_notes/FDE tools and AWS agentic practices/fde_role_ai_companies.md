# The Forward Deployed Engineer (FDE) Role at AI and Data Companies, 2025-2026

Research date: 2026-12-09. Method: about 25 search/fetch calls. Primary sources were fetched where possible: OpenAI careers, Palantir Lever, Databricks careers, Ramp's engineering blog, Pragmatic Engineer, a16z, First Round Review, Latent Space, TechCrunch and TechRadar. Some Anthropic, Scale, Salesforce, Sierra and Ramp postings could only be read through VC job-board mirrors or aggregators. Direct Greenhouse fetches for Anthropic redirected to the index page. Each such source is flagged.

---

## 1. How companies describe the FDE role in current postings (responsibilities, skills, named tech)

### Takeaway
At every company sampled, the posting describes an engineer who writes production code inside customer systems and owns the full path from discovery and scoping, through prototype, to production rollout. Each posting also says the FDE must turn what they learn into reusable patterns and feed it back to product or research. The AI labs (Anthropic, OpenAI) name agent-era artifacts: MCP servers, sub-agents, agent skills and evals. Data and platform companies (Databricks, Salesforce, Palantir) name their own platform stacks.

### Cited Findings

**Anthropic (Applied AI / GTM)**
- FDE, Applied AI. San Francisco, New York and Seattle. $280k-$320k base. Last published Dec 8, 2026. The team "embeds directly with our most strategic customers". The FDE works with Post-Sales, Product and Engineering. — [Index Ventures mirror of Anthropic posting](https://www.indexventures.com/startup-jobs/anthropic/forward-deployed-engineer-6/)
- Responsibilities: "Work within customer systems to build production applications with Claude models". Deliver "technical artifacts such as MCP servers, sub-agents, and agent skills for production workflows". Provide "white glove deployment support for Anthropic products in enterprise environments". Codify repeatable deployment patterns and feed insights back to Product/Engineering. About 25% travel. — [Index Ventures mirror](https://www.indexventures.com/startup-jobs/anthropic/forward-deployed-engineer-6/)
- Requirements: 4+ years in a technical customer-facing role, or as a SWE with consulting experience. Production LLM experience including "advanced prompt engineering, agent development, evaluation frameworks," and deployment at scale. Strong Python, ideally also TypeScript or Java. "High agency" in ambiguity. Strong communication "for customer discovery". Preferred: financial services or healthcare/life sciences vertical, enterprise IT systems, prior FDE or professional services experience. — [Index Ventures mirror](https://www.indexventures.com/startup-jobs/anthropic/forward-deployed-engineer-6/)
- Staff FDE (GTM), $280k-$320k: "Own technical strategy for a key account or vertical". "Work within customer systems to build production applications and agent components with Claude". Lead discovery and architecture reviews, and represent Anthropic to VP and C-level stakeholders. Requirements include "Hands-on experience with LLMs and agents is expected. Side projects and prototypes count." and "everyday use of AI coding tools with the judgment to review and steer". Former technical founders are encouraged to apply. — [Index Ventures mirror](https://www.indexventures.com/startup-jobs/anthropic/staff-forward-deployed-engineer/)
- Older Anthropic FDE Applied AI posting (March 2026, NYC, $200k-$300k) asked for 4+ years of experience. A London FDE posting (Sep 2026) listed GBP 225k-255k. — [WebSearch summary of General Catalyst / Index listings](https://jobs.generalcatalyst.com/companies/anthropic/jobs/70192292-forward-deployed-engineer-applied-ai) (snippet only)

**OpenAI**
- FDE, SF. $185K-$300K plus equity. Hybrid 3 days a week. "Travel up to 50% is required." Team mission: "partners with customers to turn research breakthroughs into production systems." — [OpenAI careers](https://openai.com/careers/forward-deployed-engineer-(fde)-sf-san-francisco/)
- Responsibilities: own "discovery, technical scoping, system design, build, and production rollout" for "complex end-to-end deployments of frontier models in production". Take delivery "from first prototype to stable production". "Write code directly when progress or clarity depends on it". "Turn repeatable patterns into tools, playbooks, or reusable building blocks". Share field feedback with Research and Product. "Eval-driven feedback that changes product and model roadmaps." — [OpenAI careers](https://openai.com/careers/forward-deployed-engineer-(fde)-sf-san-francisco/)
- Fit criteria: 5+ years of engineering or technical deployment experience including customer-facing work. "production-grade frontend and backend code". Experience building or deploying LLM systems. Named languages: Python and JavaScript "or comparable stacks". — [OpenAI careers](https://openai.com/careers/forward-deployed-engineer-(fde)-sf-san-francisco/)
- OpenAI also posts variants: AI Infra FDE (semiconductor and inference optimization), Forward Deployed Software Engineer, FDE Platform Engineer and Technical Deployment Lead (turning customer patterns into reusable products), and a London Spanish-speaking FDE. — [OpenAI careers search results](https://openai.com/careers/platform-engineer-forward-deployed-engineering-(fde)-sf-san-francisco/) (titles and snippets only)

**Palantir (originator)**
- FDSE, London, "Delta / Full-time / Hybrid". "deploying software and AI into the high stakes operations". "Wrestle with data at a scale that breaks assumptions". "Build custom applications, LLM workflows, and production solutions engineered for a specific customer's reality". "Own relationships with stakeholders from the users in the weeds to the executives". Requirements: Python, Java, C++ or TS/JS. "6+ months of relevant, post-college work experience". "Experience developing secure applications, including applying secure coding practices." — [Palantir Lever](https://jobs.lever.co/palantir/5168e8fd-fec1-4fea-b7a1-81bdaea65850)
- Variant postings: Tactical Edge FDSE asks for "containers (Docker/Podman) and orchestration (OpenShift/Kubernetes)". US Government roles require security clearance eligibility. Typical travel is 25-50%. — [Palantir Lever search results](https://jobs.lever.co/palantir/3d0d9d92-0321-4459-a17d-fa1a76636a43) (snippets)
- Palantir "Build to Apply" FDSE (NYC): candidates may submit "a recorded demo" in place of a traditional application, "which demonstrates both their technical skills in Foundry and AIP and their abilities to communicate solution to challenging problems." — [Palantir Lever search snippet](https://jobs.lever.co/palantir/08de0376-68e1-460b-bd4c-42b57f8a0ecc) (the posting now returns 404, so it has closed)
- Titles: "Delta" = Forward Deployed Software Engineer; "Echo" = Deployment Strategist, focused on the customer's mission, stakeholders and adoption. Palantir's (2019) "Dev versus Delta" post contrasts "one capability, many customers" with "one customer, many capabilities". — [Pragmatic Engineer](https://newsletter.pragmaticengineer.com/p/forward-deployed-engineers); Echo definition via secondary sources: [Paraform](https://www.paraform.com/blog/forward-deployed-engineer-vs-deployment-strategist), [Palantir Deployment Strategist posting](https://jobs.lever.co/palantir/e0ab8226-b928-4e3a-bf87-08fe7b1ea595) (2019 post not fetched directly; older material)

**Databricks**
- "AI Engineer – Forward Deployed Engineering (AI FDE)". US remote. $182,000-$250,208 plus bonus and equity. Sits in Professional Services. Duties: "Develop cutting-edge GenAI solutions", "Own production rollouts of consumer and internally facing GenAI applications", serve as trusted advisor, speak at Data + AI Summit, influence roadmap. Requirements: GenAI apps (RAG, multi-agent systems, Text2SQL, fine-tuning) with HuggingFace, LangChain and DSPy. "Expertise in deploying production-grade GenAI applications, including evaluation and optimizations". pandas, scikit-learn and PyTorch. "production-grade machine learning deployments on AWS, Azure, or GCP". Preferred: Databricks and Apache Spark. Customer travel every 4-8 weeks. — [Databricks careers](https://www.databricks.com/company/careers/professional-services-operations/ai-engineer---fde-forward-deployed-engineer-8546367002)
- A separate Databricks "Forward Deployed Engineer (FDE)" posting is a software role spanning backend, frontend and integrations, with familiarity with OpenAI, Anthropic and Gemini APIs. — [Databricks careers, search snippet](https://www.databricks.com/company/careers/professional-services-operations/forward-deployed-engineer-fde-8251094002) (snippet only)

**Scale AI** (aggregator copies only)
- FDE, GenAI: "deliver critical data solutions, collaborate with customers, and lead projects in Generative AI". "large-scale data processing and distributed systems". "cloud-based infrastructure". SF pay $179,400-$224,250 plus equity. Senior FDAI Engineer, Enterprise: hands-on model training or fine-tuning, SOC 2/GDPR/HIPAA, Docker/Kubernetes, CI/CD, vector databases. — [Built In](https://builtin.com/job/forward-deployed-engineer-genai/7584858); [Dice](https://www.dice.com/job-detail/2c937ad5-94ef-404e-94fa-92420d75c2a4) (aggregators; unverified against Scale's careers page)

**Salesforce (Agentforce FDE)** (aggregator copies)
- Advanced Apex, Lightning Web Components, Flows and JavaScript, plus Python or Java in some postings. Data Cloud and Agentforce platform experience. "architect enterprise data ecosystems integrating Salesforce Data Cloud and external platforms". Salesforce DX, Git, CI/CD. Certifications: Agentforce Specialist, Data Cloud Consultant, Platform Developer II. 25-50% travel. 6-10+ years of experience. — [Built In](https://builtin.com/job/agentforce-forward-deployed-engineer/8594913); [The Muse](https://www.themuse.com/jobs/salesforce/forward-deployed-engineer-agentforce-data-cloud) (aggregators; at least one posting was removed March 2026)
- Salesforce's senior FDE description covers implementation, agentic AI solutions, data integration and debugging. — [Pragmatic Engineer](https://newsletter.pragmaticengineer.com/p/forward-deployed-engineers)

**Ramp**
- Titles: "Software Engineer, Forward Deployed" and "Software Engineer, Forward Deployed AI / AI Solutions". "Strong coding ability in at least one of: Python, TypeScript/JavaScript, Java, Go". "design secure, scalable systems and produce clear technical documentation". "Strong fundamentals in ML/GenAI, including problem decomposition, evaluation, and deployment trade-offs". NYC $189k-$330k. — [General Catalyst job board mirror](https://jobs.generalcatalyst.com/companies/ramp-2/jobs/87945050-software-engineer-forward-deployed-ai-solutions) (aggregator snippet)
- Ramp's own blog: FDEs make "heavy use of Cursor and Claude Code". The team grew from 2 to 16 FDEs in about 1.5 years, and 7 of the 16 are former founders. — [Ramp Builders blog](https://builders.ramp.com/post/forward-deployed-engineering) (undated)

**Sierra** (titles: "Software Engineer, Agent" / "Agent Engineer"; also "Forward Deployed Infrastructure Engineer")
- "build and ship highly performant, reliable, and intuitive AI agents". Own the "Agent Development Life Cycle (ADLC)... from initial pilot through deployment and continuous iteration". Work "directly with leaders at some of the world's largest enterprises". Nice-to-haves: "eval frameworks, agent tooling, RAG pipelines, and prompt engineering", React/TypeScript/Go, founder experience. USD 180k-390k. — [Thrive Capital job board mirror](https://jobs.thrivecap.com/companies/sierra-2-90e5d64d-40bb-415e-bbca-4108552c8ee9/jobs/46854704-software-engineer-agent) (posted 6+ months before fetch)
- Pragmatic Engineer calls Sierra's Agent Engineer "nearly identical" to an AI-focused FDE. Expected knowledge: LLMs, vector databases, RAG, prompt engineering, agent architecture, orchestration engines. — [Pragmatic Engineer](https://newsletter.pragmaticengineer.com/p/forward-deployed-engineers)
- Sierra reportedly rebuilt its interview loop in January 2026 to be "AI-native", with candidates building alongside coding agents during the onsite. — [DataInterview guide](https://www.datainterview.com/blog/sierra-forward-deployed-engineer-interview) (single secondary source; unverified)

**Decagon / Harvey**
- Decagon uses "Agent Product Managers" who are "relatively technical" and stand up support agents. — [a16z, Trading Margin for Moat (June 2025)](https://a16z.com/services-led-growth/)
- No Harvey FDE posting was found (see Gaps).

### Inferences
- Postings consistently describe a lifecycle of discovery → scoping → prototype → production rollout → generalize/feed back. A portfolio project framed explicitly around those phases would mirror posting language closely.
- The AI-lab postings (Anthropic, OpenAI, Sierra) have moved from "integrate our API" to "build agents, tools and evals in production". Anthropic names MCP servers, sub-agents and agent skills as deliverables. An agentic job-application system that exposes its tools via MCP and ships with an eval suite maps almost one-to-one onto that list.
- Palantir's "Build to Apply" recorded demo, and Anthropic's "side projects and prototypes count", both signal that a demoed, working project is an accepted hiring artifact.

### Gaps
- Could not fetch Anthropic's Greenhouse pages directly (they redirected to the index). Anthropic data came from Index Ventures mirrors, which appear to copy the posting text verbatim.
- No Harvey FDE posting was found. Decagon was found only via a16z's description, not a posting.
- Scale AI, Salesforce, Sierra and Ramp posting details came from aggregators and VC job boards, not official career pages.

---

## 2. Recurring languages, frameworks, cloud, data, LLM/agent tooling, and infra, with rough frequency

### Takeaway
Across 12 sampled posting families, Python and TypeScript/JavaScript dominate. LLM/agent skills (prompt engineering, agent development, evals, RAG) are the next most common cluster. Named cloud providers, IaC (Terraform) and named observability tools are almost absent. Postings ask for "production" and "secure" systems in general terms rather than listing infrastructure products.

### Cited Findings
Tally, compiled by the researcher from the postings cited in section 1. The postings counted are: Anthropic FDE, Anthropic Staff FDE, OpenAI FDE, Palantir FDSE London, Palantir Tactical Edge, Palantir Build-to-Apply, Databricks AI FDE, Databricks FDE (software), Scale FDE/Enterprise, Salesforce Agentforce FDE, Ramp FDE, and Sierra Agent Engineer. This is a small convenience sample, not a statistical survey.

| Item | Postings naming it (of ~12) | Where |
|---|---|---|
| Python | ~7 | Anthropic x2, OpenAI, Palantir, Salesforce (some), Ramp; Databricks implied via pandas/PyTorch |
| TypeScript / JavaScript | ~7 | Anthropic x2, OpenAI (JS), Palantir, Salesforce (JS/LWC), Ramp, Sierra |
| Java | ~5 | Anthropic x2, Palantir, Salesforce, Ramp |
| Go | 2 | Ramp, Sierra |
| C++ | 1 | Palantir |
| Frontend (React / "frontend and backend") | ~4 | OpenAI, Sierra, Databricks FDE, Palantir (generic "front-end frameworks") |
| Evals / evaluation frameworks | ~5 | Anthropic, OpenAI, Databricks, Sierra, Ramp |
| Prompt engineering / agent development | ~4 | Anthropic, Sierra, Databricks (multi-agent), Palantir ("LLM workflows") |
| RAG / vector DBs | ~3 | Databricks, Sierra, Scale Enterprise |
| MCP servers / sub-agents / agent skills | 1 | Anthropic |
| AI coding tools (Cursor, Claude Code) | 2 | Anthropic Staff, Ramp blog |
| LLM frameworks (LangChain, DSPy, HuggingFace) | 1 | Databricks |
| Named model APIs (OpenAI/Anthropic/Gemini) | 1-2 | Databricks FDE; implicitly every lab posting |
| Named cloud (AWS/Azure/GCP) | 1-2 | Databricks (all three); Ramp aggregator lists AWS |
| Docker / Kubernetes / OpenShift | 2 | Palantir Tactical Edge, Scale Enterprise |
| CI/CD, Git | 2 | Salesforce, Scale Enterprise |
| Compliance / secure coding (SOC2, HIPAA, GDPR) | 2 | Palantir, Scale Enterprise |
| SQL / Text2SQL / data processing | ~3 | Databricks (Text2SQL, Spark), Scale (large-scale data), Palantir ("data at a scale") |
| Terraform / IaC | 0 | none found |
| Named observability tools (Datadog, LangSmith, OpenTelemetry) | 0 | none found |

Sources: [Anthropic FDE](https://www.indexventures.com/startup-jobs/anthropic/forward-deployed-engineer-6/), [Anthropic Staff FDE](https://www.indexventures.com/startup-jobs/anthropic/staff-forward-deployed-engineer/), [OpenAI FDE](https://openai.com/careers/forward-deployed-engineer-(fde)-sf-san-francisco/), [Palantir FDSE](https://jobs.lever.co/palantir/5168e8fd-fec1-4fea-b7a1-81bdaea65850), [Databricks AI FDE](https://www.databricks.com/company/careers/professional-services-operations/ai-engineer---fde-forward-deployed-engineer-8546367002), [Scale (Built In)](https://builtin.com/job/forward-deployed-engineer-genai/7584858), [Salesforce (Built In)](https://builtin.com/job/agentforce-forward-deployed-engineer/8594913), [Ramp (GC mirror)](https://jobs.generalcatalyst.com/companies/ramp-2/jobs/87945050-software-engineer-forward-deployed-ai-solutions), [Sierra (Thrive mirror)](https://jobs.thrivecap.com/companies/sierra-2-90e5d64d-40bb-415e-bbca-4108552c8ee9/jobs/46854704-software-engineer-agent)

Additional tooling evidence from practitioner accounts:
- OpenAI FDEs build evals "with user input and labeling, then optimized through 'hill-climbing'". They contributed to the Realtime API and the OpenAI Agents SDK, which succeeded the Swarm framework. — [Pragmatic Engineer (Aug 2025)](https://newsletter.pragmaticengineer.com/p/forward-deployed-engineers)
- Latent Space / Kepler examples include building a Parquet viewer overnight, Groovy scripts, Cassandra and S3. The post says "enforce provenance" so every number traces to its source. — [Latent Space, Vinoo Ganesh](https://latent.space/p/forward-deployed-engineer-best-practices/) (date shown as "Sep 12", year not shown; likely 2025)

**AWS-specific mentions** (noted only; AWS's own roles are covered by another researcher):
- Databricks AI FDE requires "production-grade machine learning deployments on AWS, Azure, or GCP." — [Databricks careers](https://www.databricks.com/company/careers/professional-services-operations/ai-engineer---fde-forward-deployed-engineer-8546367002)
- A Ramp FDE aggregator listing includes AWS in its skills list. — [Ramp search results](https://jobs.generalcatalyst.com/companies/ramp-2/jobs/87945050-software-engineer-forward-deployed-ai-solutions) (aggregator)
- TechRadar (Oct 16, 2026) reports AWS committing $1 billion to FDEs, alongside OpenAI's $4B and Anthropic's plan to train 10,000 specialist engineers by end of 2027. — [TechRadar Pro](https://techradar.com/pro/thousands-of-specialized-engineers-deployed-by-aws-anthropic-to-prove-ai-is-worth-the-investment)
- No sampled AI-lab FDE posting named Bedrock, AgentCore, Lambda or other specific AWS services.

### Inferences
- For a portfolio, Python plus TypeScript covers roughly every sampled posting. Evals plus agent/tool development is the most differentiating skill cluster.
- Because postings rarely name infrastructure products, the infrastructure in a project mostly serves as evidence of "production-grade, secure" delivery. Concrete choices such as AWS, IaC, tracing and CI/CD are worth showing, but they are not keyword requirements. Several postings name customer clouds (AWS/Azure/GCP) and customer constraints (SOC2/HIPAA, secure coding). That suggests showing least-privilege IAM, secrets handling and PII handling as a practical signal.

### Gaps
- No large-sample keyword frequency study of FDE postings was found. The table above is a hand tally of about 12 postings.
- Terraform, named observability tools (LangSmith, Langfuse, Datadog, OpenTelemetry) and named eval frameworks did not appear in any sampled posting. Absence in this sample does not prove they are absent across the market.

---

## 3. Working practices that define the role

### Takeaway
Primary and practitioner sources agree on a core loop. First, scope hard: question every requirement. Then embed on-site and observe real workflows, and prototype fast (often with synthetic data). Build evals to validate, ship to production on customer infrastructure, and document. Finally, deliberately decide what to generalize into the platform and what to discard, and push the rest back to product and research.

### Cited Findings
- OpenAI FDE projects run in three phases. (1) Early scoping: on-site, prototyping with synthetic data. (2) Validation: checking the scoped work is the most valuable thing, and building evals. (3) Delivery: on-site a few days a week, with the build mostly at OpenAI offices. — [Pragmatic Engineer (Aug 12, 2025)](https://newsletter.pragmaticengineer.com/p/forward-deployed-engineers)
- OpenAI feedback-loop example: in a voice call-center deployment, FDEs built evals, took the data back to research and improved the model. The work also improved the Realtime API. — [Pragmatic Engineer](https://newsletter.pragmaticengineer.com/p/forward-deployed-engineers)
- OpenAI posting language: "Scope work, sequence delivery, and remove blockers early", "Balance scope, speed, and quality", "Turn repeatable patterns into tools, playbooks, or reusable building blocks". — [OpenAI careers](https://openai.com/careers/forward-deployed-engineer-(fde)-sf-san-francisco/)
- Ramp principles: "Always be scoping" (question every requirement; often existing tools suffice). "Generalize our work" (guard against how "ad-hoc customizations pollute the codebase"). "Do more" ("Perfect is the enemy of good"). "We win when our customers win" (metrics tied to customer outcomes). Priorities in order: serve existing customers, speed onboarding and activation, expand product capabilities. — [Ramp Builders blog](https://builders.ramp.com/post/forward-deployed-engineering)
- Ramp example: a per diem reimbursement abstraction built for one government contractor was reused by other customers (the "flywheel effect"). Pragmatic warns against an "octopus" of customer-specific code. — [Pragmatic Engineer](https://newsletter.pragmaticengineer.com/p/forward-deployed-engineers)
- Palantir FDE week: customer project work (primary), fixing Palantir's platform when it blocked customer work, and minimal internal meetings. — [Pragmatic Engineer](https://newsletter.pragmaticengineer.com/p/forward-deployed-engineers) (describes older Palantir practice)
- Latent Space / Kepler practices: learn the customer's "nouns and verbs", since the same concept has different names across teams. Watch people work: an analyst's resistance to Parquet turned out to be her need to open CSVs and inspect rows. "the output needs to be a product rather than just one happy customer". Decide deliberately what to platform-ize, with the "vinoo.groovy" script as the cautionary tale. Enforce provenance so errors surface as failures instead of the system "improvising". — [Latent Space](https://latent.space/p/forward-deployed-engineer-best-practices/)
- First Round (Feb 24, 2026): Palantir teams "prototype one day and show results the next" on-site at factories. Ironclad legal engineers merged code and held weekly code reviews with the CTO. FDEs skip the "solutions engineer → PM → sprint planning" chain. At Serval, FDEs clear the "Feature Garage" P2 backlog, addressing underlying needs rather than literal requests, and spend about 20% of their time with customers. Managers, not FDEs, should police scope. — [First Round Review](https://review.firstround.com/so-you-want-to-hire-a-forward-deployed-engineer/)
- Sierra frames the work as an Agent Development Life Cycle: "complete ownership and autonomy from initial pilot through deployment and continuous iteration". — [Sierra posting (Thrive mirror)](https://jobs.thrivecap.com/companies/sierra-2-90e5d64d-40bb-415e-bbca-4108552c8ee9/jobs/46854704-software-engineer-agent)
- a16z's eight recommended practices: sell smart (start small), align incentives with AEs, "build reusable libraries and easy-to-integrate APIs", "Leave a trail: document everything", build or buy automation, hire "curious hustlers with high agency", create "tight feedback loops between the front lines and product", and be there in person. — [a16z, Joe Schmidt, June 4, 2025](https://a16z.com/services-led-growth/)
- Anthropic: "Identify and codify repeatable deployment patterns" and feed insights to Product/Engineering. — [Anthropic posting mirror](https://www.indexventures.com/startup-jobs/anthropic/forward-deployed-engineer-6/)

### Inferences
- The artifacts that best signal FDE practice are:
  - a scoping or discovery doc (requirements questioned and cut);
  - a thin end-to-end slice in production;
  - an eval suite with a baseline and a hill-climbing history;
  - a runbook or handoff doc;
  - a "generalize vs. one-off" decision log, or a list of reusable components extracted.
- Provenance and traceability (every output traceable to its inputs) is an FDE value Latent Space calls out explicitly. For an agentic job-application system, that maps naturally to audit trails of which job posting, resume version and prompt produced each application.

### Gaps
- Few sources describe formal handoff or enablement practices in detail. Most mention documentation ("leave a trail") and playbooks only in general terms.

---

## 4. How FDEs differ from solutions architects, sales engineers, and consultants; what makes a great FDE

### Takeaway
The canonical distinction is that FDEs write production code on customer infrastructure and contribute back to the product. Solutions architects advise and build POCs on offline data, and consultants sell hours and one-off recommendations. In practice, 2026 coverage says many FDE roles have drifted toward solutions engineering or implementation, so the label alone is unreliable. Practitioners consistently cite grit/drive, strong engineering fundamentals, customer empathy, independent thinking and founder-like ownership as what makes a great FDE.

### Cited Findings
**Distinctions**
- OpenAI: Solutions Architects "are more advisory, rarely write code on customer infrastructure" and build POCs on anonymized or offline data. FDEs "write code on customer infrastructure using customer tooling." — [Pragmatic Engineer](https://newsletter.pragmaticengineer.com/p/forward-deployed-engineers)
- Consultants make one-off recommendations, while FDEs work long-term with a customer and contribute to the core product. — [Pragmatic Engineer](https://newsletter.pragmaticengineer.com/p/forward-deployed-engineers)
- Consulting "sells hours", while an FDE function should build a reusable asset. The author warns against "a services/consulting team with a better title" and argues the function should report to product, not sales. — [Latent Space](https://latent.space/p/forward-deployed-engineer-best-practices/)
- Former Palantir FDE recruiting lead Shilpa Balaji says implementation and configuration are important, but "that's not forward deployed engineering." First Round's Tiffany Siu warns that a role measured by deals closed or demos run is sales, not FDE. — [First Round Review (Feb 2026)](https://review.firstround.com/so-you-want-to-hire-a-forward-deployed-engineer/)
- Counterpoint: a16z treats the FDE largely as a rebranded professional-services employee, "sometimes rebranded as a forward deployed engineer or an implementation/solutions specialist." — [a16z](https://a16z.com/services-led-growth/)
- 2026 reality check: the role has become "something of an 'AI-pilled solutions architect + product engineer combo'", and FDEs "rarely contribute back to platforms in practice at most companies in 2026." — [Pragmatic Engineer, updates](https://newsletter.pragmaticengineer.com/p/forward-deployed-engineers)
- Pragmatic Engineer, March 26, 2026: engineers report "less software engineering, and even less platform engineering". One FDE hire described an "IT services mindset" and quit after four weeks. A recruiter estimates "only maybe 10% of the market wants that role." — [Pragmatic Engineer, "Is the FDE role becoming less desirable?"](https://newsletter.pragmaticengineer.com/p/is-the-fde-role-becoming-less-desirable)
- Title inflation examples: "forward deployed equity researcher" and "forward deployed sales engineer". — [Latent Space](https://latent.space/p/forward-deployed-engineer-best-practices/)
- Adjacent titles for similar work: Solutions Architect, Sales Engineer, Technical Delivery Engineer, Agent Engineer (Sierra) and Agent Product Manager (Decagon). — [Pragmatic Engineer](https://newsletter.pragmaticengineer.com/p/forward-deployed-engineers); [a16z](https://a16z.com/services-led-growth/)

**What makes a great FDE**
- Ramp: (1) "Drive and work ethic", which Ramp calls "the single best predictor of real-world performance". (2) Engineering fundamentals (coding, debugging, data structures, system design) as a bar to pass. (3) Customer empathy: handling tense situations and negotiating scope. (4) Communication. — [Ramp Builders blog](https://builders.ramp.com/post/forward-deployed-engineering)
- First Round interviewees: independent thinking (no playbook; dogmatism is a red flag), grit ("willingness to eat pain"; "grinders"), a technical bar where top FDEs "could have been staff engineers", compulsive building (side projects, tools, OSS), business curiosity, and founder-like traits (product sense, enjoy closing). — [First Round Review](https://review.firstround.com/so-you-want-to-hire-a-forward-deployed-engineer/)
- Latent Space: the most valuable engineers were not those who shipped most for customers but those who "came back and changed what we built." — [Latent Space](https://latent.space/p/forward-deployed-engineer-best-practices/)
- Palantir: FDE responsibilities "look similar to those of a startup CTO". — [Pragmatic Engineer](https://newsletter.pragmaticengineer.com/p/forward-deployed-engineers)
- Ode with Anthropic CEO Chris Taylor: "Very few are capable of building your flagship AI product feature". Many FDEs can roll out tools like Claude Code, but few can build core AI features. — [TechCrunch, July 30, 2026](https://techcrunch.com/2026/07/30/forward-deployed-engineers-are-the-AI-industrys-latest-talent-obsession/)

**Market context (2025-2026)**
- Indeed FDE postings grew more than tenfold in 2025 vs 2024. Public-company transcript mentions went from 8 to 50 (AlphaSense via WSJ). — [Pragmatic Engineer, Mar 2026](https://newsletter.pragmaticengineer.com/p/is-the-fde-role-becoming-less-desirable)
- Lightcast counted about 200 US FDE ads in 2023, a similar number in 2024, about 1,200 in 2025 and 7,300 in the first nine months of 2026. Top advertisers include Deloitte, Accenture, KPMG and Google. — [TechRadar Pro, Oct 2026](https://techradar.com/pro/thousands-of-specialized-engineers-deployed-by-aws-anthropic-to-prove-ai-is-worth-the-investment)
- Indeed counted 5,330 FDE postings in April 2026 vs 643 a year earlier (Business Insider via CPO Magazine). Lightcast median advertised FDE pay is above $188k vs about $145k for SWEs. — [CPO Magazine](https://www.cpomagazine.com/?p=42726) (secondary)
- Christian & Timbers estimates only about 2,000 US engineers can reliably deliver enterprise AI ROI, and about 17,000 US FDEs are on the market. 70% of companies planned FDE hiring by end of Q2 2026. Anthropic (Ode) and OpenAI (the "Deployment Company") have launched FDE-staffed services ventures. — [TechCrunch](https://techcrunch.com/2026/07/30/forward-deployed-engineers-are-the-AI-industrys-latest-talent-obsession/) (search-firm estimates; methodology self-reported)
- In August 2025, OpenAI's FDE team (led by Colin Jarvis) had grown from 2 to more than 10 across 8 cities. OpenAI deliberately does not offer FDEs as mass-market professional services. — [Pragmatic Engineer](https://newsletter.pragmaticengineer.com/p/forward-deployed-engineers). Conflict: The New Stack (May 2026) reportedly says OpenAI set up the team in 2024, while Pragmatic implies early 2025 ([The New Stack, snippet only](https://thenewstack.io/forward-deployed-engineers-ai/?p=22824888)).
- a16z noted OpenAI had 22 of 311 open roles in forward-deployed or solutions positions in June 2025. — [a16z](https://a16z.com/services-led-growth/)

### Inferences
- A job seeker's portfolio should show the parts that separate FDEs from solutions architects: real production code, real integrations with messy external systems, and evidence of generalizing work into reusable components. A slide-ware POC is not enough.
- Because many 2026 "FDE" postings are implementation roles, candidates should probe in interviews whether the role writes production code and contributes back to the product, as First Round and Pragmatic advise.

### Gaps
- The FT, WSJ and Business Insider originals were not fetched. Their numbers come via secondary reporting and conflict somewhat (800% vs 1,000% vs ~10x growth, depending on source, period and dataset).
- The SVPG (Marty Cagan) take on FDEs was not located in this pass.

---

## 5. What hiring managers look for in interviews and portfolios

### Takeaway
Hiring managers test four things. First, decomposition of open-ended, ambiguous customer problems (Palantir-style case prompts). Second, a standard SWE coding bar. Third, the ability to present a real problem you solved with technology and its business impact. Fourth, signals of ownership, such as founding, teaching or side projects. Demo-based applications (Palantir Build to Apply) and AI-native build-with-agents onsites (reported at Sierra) are emerging formats.

### Cited Findings
- Palantir case interviews gave candidates a real customer-style problem, for example insider trading. Candidates designed a solution, identified the data needed and listed questions for the customer. — [First Round Review](https://review.firstround.com/so-you-want-to-hire-a-forward-deployed-engineer/)
- Ironclad asked candidates to present a problem from their career and how they used technology to solve it. One candidate showed a physical deal room and the Excel macros he built to automate future closings. — [First Round Review](https://review.firstround.com/so-you-want-to-hire-a-forward-deployed-engineer/)
- "Coding still matters": Palantir FDEs went through the same interview loops as SWEs. — [First Round Review](https://review.firstround.com/so-you-want-to-hire-a-forward-deployed-engineer/)
- Signals: energy for open-ended prompts and high ownership. Red flags: dogmatism and a long specialized career at one large company. — [First Round Review](https://review.firstround.com/so-you-want-to-hire-a-forward-deployed-engineer/)
- Ramp's predictive signals: teaching or leadership (TAs, club leaders), "service orientation", founder background and early-stage startup experience. Ramp hires some strong new grads into pods led by 4-15-year veterans. — [Pragmatic Engineer](https://newsletter.pragmaticengineer.com/p/forward-deployed-engineers); [Ramp Builders blog](https://builders.ramp.com/post/forward-deployed-engineering)
- Anthropic Staff FDE: "Hands-on experience with LLMs and agents is expected. Side projects and prototypes count." Also "everyday use of AI coding tools with the judgment to review and steer". — [Anthropic posting mirror](https://www.indexventures.com/startup-jobs/anthropic/staff-forward-deployed-engineer/)
- Palantir Build to Apply accepts a recorded demo showing "technical skills in Foundry and AIP and their abilities to communicate solution to challenging problems." — [Palantir Lever snippet](https://jobs.lever.co/palantir/08de0376-68e1-460b-bd4c-42b57f8a0ecc) (posting now closed)
- Sierra's onsite is reportedly "AI-native", with candidates building with coding agents. — [DataInterview](https://www.datainterview.com/blog/sierra-forward-deployed-engineer-interview) (secondary, unverified)
- Elite FDEs are described as delivering "multiple tens of millions of dollars of ROI impact". Hiring executives frame value in measurable business outcomes. — [TechCrunch](https://techcrunch.com/2026/07/30/forward-deployed-engineers-are-the-AI-industrys-latest-talent-obsession/)
- Role-success metrics suggested to founders: quota, user adoption and usage. Ramp ties FDE metrics to customer and business outcomes, not features shipped. — [First Round Review](https://review.firstround.com/so-you-want-to-hire-a-forward-deployed-engineer/); [Ramp Builders blog](https://builders.ramp.com/post/forward-deployed-engineering)

### Inferences
- A strong FDE portfolio piece would include:
  - a short recorded demo, following the Palantir Build-to-Apply precedent;
  - a written problem decomposition with the clarifying questions the builder would ask a customer;
  - measurable outcomes (eval scores, latency, cost per application, time saved);
  - evidence of working with AI coding tools with judgment.
- Framing the job-application system as if for a "customer" (the job seeker as user, with job boards and ATSs as legacy integrations) lets the candidate show customer discovery, scoping and integration skills, not just code.

### Gaps
- No primary source from Anthropic, OpenAI or Databricks describes their FDE interview loop in detail. Only the posting language and second-hand accounts are available.
- No hiring manager quote was found that explicitly evaluates personal portfolio projects for FDE roles, beyond "side projects and prototypes count" (Anthropic) and the Palantir demo track.
