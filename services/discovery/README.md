# discovery

**Status:** not started. **Milestone:** M2.

Daily job. Runs saved Google Jobs queries through a `GoogleJobsProvider` (SerpApi first), extracts the ATS and board token from each apply URL, and upserts `company_boards`. Postings on an unrecognised ATS are stored as manual-source postings.

- **Triggered by:** EventBridge Scheduler
- **Writes:** company_boards, postings

Design context: [architecture](../../docs/architecture.md), [services](../../docs/services.md), [data model](../../docs/data-model.md).
