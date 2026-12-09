# tracker_api

**Status:** not started. **Milestone:** M3.

API behind Cognito. Lists cards, records decisions (idempotent per manifest), holds task tokens server-side and calls SendTaskSuccess, issues presigned download URLs only for an approved manifest whose hash matches, and records 'I submitted'.

- **Triggered by:** API Gateway
- **Writes:** review_decisions, submissions

Design context: [architecture](../../docs/architecture.md), [services](../../docs/services.md), [data model](../../docs/data-model.md).
