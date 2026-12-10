# pollers

**Status:** not started. **Milestone:** M2.

One poller per ATS (Greenhouse, Lever, Ashby; SmartRecruiters and Workable daily). Conditional GET with the stored ETag, gzip, one request per host at a time, at least 1 s apart. Detects new, edited and removed postings; a posting missing from two good fetches is closed.

- **Triggered by:** EventBridge Scheduler, every 6 h with jitter
- **Writes:** postings, posting snapshots in S3, a screening-and-scoring request per new or edited posting

Design context: [architecture](../../docs/architecture.md), [services](../../docs/services.md), [data model](../../docs/data-model.md).
