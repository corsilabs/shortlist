# scoring

**Status:** not started. **Milestone:** M2.

Screens posting text for prompt injection (Guardrails), then Haiku 5.5 extracts requirements and knockout questions and scores fit 0-100 against the profile. Below the threshold the posting is closed as skipped.

- **Triggered by:** Step Functions
- **Writes:** postings.requirements, fit_score

Design context: [architecture](../../docs/architecture.md), [services](../../docs/services.md), [data model](../../docs/data-model.md).
