# rendering

**Status:** the core is built and tested in `src/shortlist/rendering/` (resolve, layout, DOCX, PDF, canonical JSON). This Lambda adapter, the hashing of files into a manifest and the S3 writes are not started. **Milestone:** M1 for the core, M3 for the adapter.

Resolves the selection against the fact sheet into render input, then builds DOCX (python-docx, fixed zip timestamps) and PDF (Typst, fixed date, ligatures off, embedded font). Hashes canonical JSON and both files. Renders twice and compares.

- **Triggered by:** Step Functions
- **Writes:** files in S3 keyed by manifest hash, the manifest

Design context: [architecture](../../docs/architecture.md), [services](../../docs/services.md), [data model](../../docs/data-model.md).
