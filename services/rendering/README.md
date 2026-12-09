# rendering

**Status:** not started. **Milestone:** M1.

Resolves the selection against the fact sheet into render input, then builds DOCX (python-docx, fixed zip timestamps) and PDF (Typst, fixed date, ligatures off, embedded font). Hashes canonical JSON and both files. Renders twice and compares.

- **Triggered by:** Step Functions
- **Writes:** files in S3 keyed by manifest hash, the manifest

Design context: [architecture](../../docs/architecture.md), [services](../../docs/services.md), [data model](../../docs/data-model.md).
