# tracker_api

**Status:** not started. **Milestone:** M3.

API behind Cognito. Lists the Jobs list and lets the owner pick a posting (creates the application and starts its execution, once per posting), pass on one with a reason, or add one by hand (D27). Lists cards, records decisions (idempotent per manifest), holds task tokens server-side and calls SendTaskSuccess, issues presigned download URLs only for an approved manifest whose hash matches, and records 'I submitted'.

- **Triggered by:** API Gateway
- **Writes:** applications (on pick), postings.passed_at and pass_reason, manually added postings, review_decisions, submissions

Design context: [architecture](../../docs/architecture.md), [services](../../docs/services.md), [data model](../../docs/data-model.md).
