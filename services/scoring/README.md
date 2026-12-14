# scoring

**Status:** built and tested against fakes, 2026-12-14; not deployed. **Milestone:** M2.

Screens posting text for prompt injection (Guardrails), then Haiku 5.5 extracts requirements and knockout questions and scores fit 0-100 against the profile. Code can only lower that score: a deal breaker, a missing must-have or pay under the owner's minimum keeps a posting below the threshold (D35). Postings at or above the threshold appear in the tracker's Jobs list for the owner to pick or pass on (D27); those below it are kept and shown only under a filter.

- **Triggered by:** one SQS message per new or edited posting, before any application exists (D37). Batch size 1, at most 2 at once; 3 attempts, then a dead-letter queue
- **Writes:** postings.requirements, fit_score, fit_rationale, dispatched_hash; status `unsafe` when the screen blocks

## Code

| Module | What it does |
|---|---|
| `shortlist.screening` | `PromptScreen` interface and `GuardrailsScreen`, which calls `ApplyGuardrail` in overlapping 5,000-character pieces and fails closed |
| `shortlist.llm` | The model boundary shared with tailoring: `LanguageModel`, and `ClaudeApiModel` with one `ModelSettings` per step (`SCORING` is Haiku 5.5, medium effort, no refusal fallback) |
| `shortlist.scoring.profile` | Reads only `search`, the minimum base pay and the threshold from the profile file; attestations never load |
| `shortlist.fact_sheet.experience` | Counts years of experience from role dates: each month once, so overlapping roles are not added twice. The scorer is handed this number and told not to count for itself (rule 4) |
| `shortlist.scoring.prompt` | Instructions, the cached context (preferences, the counted years, and an experience summary with no contact details), the posting message, and the reply schema generated from the pydantic model |
| `shortlist.scoring.score` | Calls the model, checks the reply (one repair if it is rejected, as in D24), and applies the three rules |
| `shortlist.scoring.assess` | The entry point: excluded company → no description → screen → score |

Tests: `tests/test_screening.py`, `tests/test_scoring.py`, and `tests/test_architecture.py`, which keeps `llm` and `screening` independent and keeps `scoring` out of tailoring, rendering, validation and the report.

## Not done yet

- Deploying the Guardrail (`infra/lib/guardrail-stack.ts`), then a live run: `shortlist score` fetches one board, screens and scores a few postings, and writes JSON (B21).
- The queue and the scoring Lambda in CDK, the Data API store, a Bedrock `LanguageModel`, and loading the profile and fact sheet from S3. The consumer loop is built (`shortlist.intake.handle_scoring_records`, D37).
- Using pass and deny reasons to tune the scorer (D27).

Design context: [architecture](../../docs/architecture.md), [decisions](../../docs/decisions.md) (D35), [services](../../docs/services.md), [data model](../../docs/data-model.md).
