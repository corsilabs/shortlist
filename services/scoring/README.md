# scoring

**Status:** not started. **Milestone:** M2.

Screens posting text for prompt injection (Guardrails), then Haiku 5.5 extracts requirements and knockout questions and scores fit 0-100 against the profile. Postings at or above the threshold appear in the tracker's Jobs list for the owner to pick or pass on (D27); those below it are kept and shown only under a filter.

- **Triggered by:** each new or edited posting, before any application exists (mechanism open: B16)
- **Writes:** postings.requirements, fit_score

Design context: [architecture](../../docs/architecture.md), [services](../../docs/services.md), [data model](../../docs/data-model.md).
