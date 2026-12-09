# tailoring

**Status:** M1 local version built (`src/shortlist/tailoring/`), resume selection only. **Milestone:** M1 local, M3 on AgentCore Runtime.

The drafting agent. Input: posting, requirements, fact sheet. Output: a resume selection (schemas/resume_selection.schema.json), a cover letter with fact citations, and answers to the posting's questions. It has read-only tools and no side effects. The M1 version has no tools at all: one request in, one JSON reply out, behind a `DraftingModel` interface so the Bedrock version replaces one adapter. The model is never sent the owner's name or contact details. Also handles the one repair and the one review revision, where the rule is remove or rewrite, never add.

- **Triggered by:** Step Functions via the AWS SDK integration
- **Writes:** selection JSON, cover letter, answers

Design context: [architecture](../../docs/architecture.md), [services](../../docs/services.md), [data model](../../docs/data-model.md).
