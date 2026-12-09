# validation

**Status:** not started. **Milestone:** M1.

The 12 hard checks (docs/architecture.md section 6), then Guardrails contextual grounding per section. Pure functions over the selection, the fact sheet and the rendered files. Every check has a failing fixture. `scripts/validate_examples.py` is the seed.

- **Triggered by:** Step Functions
- **Writes:** validation results and warnings

Design context: [architecture](../../docs/architecture.md), [services](../../docs/services.md), [data model](../../docs/data-model.md).
