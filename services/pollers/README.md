# pollers

**Status:** poller logic built and tested in `src/shortlist/discovery/`; the scheduled run that drives it is built in `src/shortlist/intake/` (D37). The Data API store, the queue and the schedule come with the DataStack. **Milestone:** M2.

One poller per ATS (Greenhouse, Lever, Ashby; SmartRecruiters and Workable daily). Conditional GET with the stored ETag, gzip, one request per host at a time, at least 1 s apart. Detects new, edited and removed postings; a posting missing from two good fetches is closed.

- **Triggered by:** EventBridge Scheduler, every 6 h with jitter
- **Writes:** company_boards, postings, one scoring-queue message per new or edited posting (D37)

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

## The scheduled run (`src/shortlist/intake/`)

| Module | Job |
| --- | --- |
| `store.py` | `PostingStore`, whose fields are the `company_boards` and `postings` columns, and `InMemoryStore`, which keeps the same rules. `save_poll` is one transaction. |
| `daily.py` | `run_daily`: polls each due board with `poll_board`, saves the poll, then dispatches each new or edited posting. A posting that never reached the screen is pending; its board is fetched without the ETag next run. One board's failure is recorded and the run moves on. `RunSummary.log_line()` is one JSON line for CloudWatch. |
| `dispatch.py` | `QueueDispatcher` (deployed: one SQS message per posting) and `InlineDispatcher` (screen, then score, then store). `handle_scoring_records` is the scoring Lambda's loop, with partial batch failures. |
| `handler.py` | `poll_handler` and `scoring_handler`, built from environment variables, with the store, model and scoring inputs as factories until their adapters exist. |

Tests: `tests/test_intake_daily.py`, `tests/test_intake_store.py`, `tests/test_intake_handler.py`.

Not yet: Greenhouse's per-job description and questions (`/jobs/{id}?questions=true`), SmartRecruiters and Workable, the Data API store, and the EventBridge schedule and SQS queue in CDK.

Design context: [architecture](../../docs/architecture.md), [services](../../docs/services.md), [data model](../../docs/data-model.md).
