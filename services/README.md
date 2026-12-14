# Services

One folder per Lambda or agent. All are empty skeletons; each README states the job, its trigger and what it writes. Python 3.12.

| Folder | Milestone | Job |
|---|---|---|
| [discovery](discovery/) | M2 | Daily job. |
| [pollers](pollers/) | M2 | One poller per ATS (Greenhouse, Lever, Ashby; SmartRecruiters and Workable daily). Logic built in `src/shortlist/discovery/`. |
| [scoring](scoring/) | M2 | Screens posting text for prompt injection (Guardrails), then Haiku 5.5 scores fit. Logic built in `src/shortlist/screening/` and `src/shortlist/scoring/`. |
| [tailoring](tailoring/) | M1 local, M3 on AgentCore Runtime | The drafting agent. |
| [validation](validation/) | M1 | The 12 hard checks (docs/architecture. |
| [rendering](rendering/) | M1 | Resolves the selection against the fact sheet into render input, then builds DOCX (python-docx, fixed zip timestamps) and PDF (Typst, fixed date, ligatures off, embedded font). |
| [email_triage](email_triage/) | M5 | SES writes raw mail to S3. |
| [tracker_api](tracker_api/) | M3 | API behind Cognito. |
