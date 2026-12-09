# validation

**Status:** all 12 hard checks are implemented in `src/shortlist/validation/`, with failing fixtures in `evals/fixtures/hard_checks/`. The grounding layer and the Lambda wrapper are not started. **Milestone:** M1.

The 12 hard checks (docs/architecture.md section 6), then Guardrails contextual grounding per section. Pure functions over the selection, the fact sheet and the rendered files. Every check has a failing fixture. The fixtures live in `evals/fixtures/hard_checks/`.

- **Triggered by:** Step Functions
- **Writes:** validation results and warnings

Design context: [architecture](../../docs/architecture.md), [services](../../docs/services.md), [data model](../../docs/data-model.md).
