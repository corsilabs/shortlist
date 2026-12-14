# pollers

**Status:** poller logic built and tested in `src/shortlist/discovery/`; the Lambda, schedule and database writes come with the DataStack. **Milestone:** M2.

One poller per ATS (Greenhouse, Lever, Ashby; SmartRecruiters and Workable daily). Conditional GET with the stored ETag, gzip, one request per host at a time, at least 1 s apart. Detects new, edited and removed postings; a posting missing from two good fetches is closed.

- **Triggered by:** EventBridge Scheduler, every 6 h with jitter
- **Writes:** postings, posting snapshots in S3, a screening-and-scoring request per new or edited posting

## What is built

| Module | Job |
| --- | --- |
| `models.py` | `Board` (a token that cannot alter the URL) and `Posting` (with its content hash). |
| `ats/` | One adapter per ATS (`greenhouse.py`, `lever.py`, `ashby.py`), each owning its URL and parser, and the `ADAPTERS` registry. Adding an ATS is one new file and one registry entry. Ashby's unlisted jobs are skipped; apply links must be https. |
| `boards.py` | Dispatches to the board's adapter and turns any malformed payload into one `BoardParseError`. |
| `http.py` | `UrllibFetcher`: `If-None-Match`, gzip with a bounded inflate (32 MB cap), `Retry-After`, and `HostThrottle` (at least 1 s between requests to a host). |
| `poll.py` | `TrackedPosting` (refuses a status that disagrees with its missed fetches) and `poll_board`: new, edited (content hash), closed after two missed good fetches, back-off of 1, 5, then 30 minutes, and `next_poll_at` (6 h, give or take 30 min). |

A 304 counts as a good fetch that repeats the last list: a posting already missing counts a second miss; every other posting stays listed. A 429, a 5xx, a network error or a body that does not parse is not a good fetch, so nothing closes. A 404 is a board error for the owner.

`tests/test_architecture.py` keeps discovery from importing anything but shared modules (`_base`, `canonical`) and itself, so it cannot reach the fact sheet, rendering or tailoring.

Checked live on 2026-12-14 against one public board on each ATS: the first poll fetched 718, 309 and 907 postings, and a repeat poll cost one 304 each.

Not yet: Greenhouse's per-job description and questions (`/jobs/{id}?questions=true`), SmartRecruiters and Workable, and storing state in `company_boards` and `postings`.

Design context: [architecture](../../docs/architecture.md), [services](../../docs/services.md), [data model](../../docs/data-model.md).
