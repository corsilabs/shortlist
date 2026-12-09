# Job data sources: verification notes (checked 2026-12-09)

Scope: a personal job-search agent that only reads postings. The user applies manually. Sources were vendor pricing pages, official API docs and live `curl` probes run on 2026-12-09 between 15:02 and 15:07 UTC. Where a primary source is silent, the verdict is "unknown" or "partly true", and any third-party claim is labeled as such.

## Summary table

| # | Item | Verdict | Current value | Source URL | Design implication |
|---|------|---------|---------------|------------|--------------------|
| 1a | SearchAPI.io: are the 100 free searches one-time or monthly? | **Unknown** from primary sources. Third parties say one-time. | The pricing page and homepage only say "Sign up for 100 free searches" and "No credit card required", with no renewal wording. Third-party comparisons (hackceleration, activepieces) say it is a one-time grant at sign-up with no monthly free plan. | https://www.searchapi.io/pricing | Plan for the 100 searches to be a one-time trial. Do not build a recurring free tier on SearchAPI. |
| 1b | SearchAPI.io: cheapest paid plan | **Confirmed** | Developer plan: $40/mo for 10,000 searches ($4 per 1,000). Hourly cap: "only up to 20% of your plan's searches each hour" (2,000/hr on Developer). No annual pricing is listed. | https://www.searchapi.io/pricing | $40/mo is far more capacity than one person needs. Use it only if SERP discovery turns out to matter. |
| 1c | SearchAPI.io: do failed or cached searches count? | **Failed: confirmed free, with exceptions. Cached: unknown.** | "We only charge for successful searches, so failed requests are free." The two exceptions are some Google Lens, Reverse Image and AI Mode image errors, and AI Mode follow-ups. The pricing page, homepage and Google Jobs docs do not mention a result cache or a `no_cache` parameter. | https://www.searchapi.io/pricing | Assume every successful call is billed, including repeated identical queries. Cache results locally. |
| 1d | SearchAPI.io: job engines | **Confirmed** (wider than Google Jobs) | Google Jobs (paginated by `next_page_token`), Google Jobs Listing, LinkedIn Jobs and Job Details, Indeed Jobs (plus reviews and salaries), Glassdoor, ZipRecruiter Jobs and Job Details, Greenhouse Jobs and Job Details, Naukri, SEEK, HelloWork and BDjobs. | https://www.searchapi.io/docs/google-jobs and https://www.searchapi.io/ | One key covers LinkedIn, Indeed and Google Jobs discovery. For Greenhouse, call the free public API directly instead of paying per search. |
| 2a | SerpApi: is the free tier still 250 searches/month? | **Confirmed** | Free: $0, 250 searches/mo, throughput 50/hr. No Legal Shield. | https://serpapi.com/pricing | 250/mo supports about 8 searches a day. That is enough for a few saved Google Jobs queries run once a day. |
| 2b | SerpApi: cheapest paid plan | **Confirmed** | Starter: $25/mo for 1,000 searches, 200/hr. The next plan is Developer at $75/mo for 5,000. | https://serpapi.com/pricing | The cheapest paid SERP option overall. |
| 2c | SerpApi: does Google Jobs cost one search per page? | **Confirmed** | "Up to 10 results are returned per page." Pagination uses `next_page_token` ("start" is discontinued), so each page is a separate request and costs one search. "Cached searches are free". The cache lasts 1h on an exact parameter match. Errored and failed searches are not counted. | https://serpapi.com/google-jobs-api and https://serpapi.com/pricing | Budget = queries × pages. Cap each query at 1–2 pages and keep parameters identical so repeat runs within 1h hit the free cache. |
| 3 | JSearch (OpenWeb Ninja) on RapidAPI: tiers | **Confirmed** (read from the RapidAPI listing's embedded plan JSON) | BASIC: $0, 200 req/mo, hard limit. RapidAPI caps all free plans at 1,000 req/hr. PRO: $25/mo, 10,000 req, 5 rps, $0.003 overage. ULTRA: $75/mo, 50,000 req, 10 rps, $0.002 overage. MEGA: $150/mo, 200,000 req, 20 rps, $0.001 overage. "Each page returned by the API counts as a single request credit (up to 10 job listings)". The paid limits are soft, so overage is billed. | https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch/pricing | The free tier gives 200 pages (about 2,000 listings) a month and cannot overrun. On paid tiers, set a client-side cap because overage is billed automatically. |
| 4a | Greenhouse Job Board API: rate limit and auth | **Partly true**: a limit is documented but no number is given. No auth is needed. | Docs: "Requests may be rate limited for security and traffic reasons." Only the application POST needs Basic Auth. No rate-limit headers were observed. | https://docs.greenhouse.io/job-board.html (redirected from developers.greenhouse.io) | Unauthenticated GETs are fine. Since no number is published, poll gently and back off on 429 or 403. |
| 4b | Greenhouse: caching headers and conditional requests | **Confirmed (observed)** | `etag: W/"…"`, `cache-control: max-age=0, private, must-revalidate`, no Last-Modified. `If-None-Match` returned **304** with 0 bytes. CloudFront `x-cache: Miss`. | Live curl of https://boards-api.greenhouse.io/v1/boards/anthropic/jobs | Store the ETag per board and send `If-None-Match`. An unchanged board then costs almost nothing. |
| 4c | Greenhouse: freshness and diff fields | **Confirmed (observed)** | Data is effectively live (max-age=0, origin hit, `x-runtime` 13 ms). The list response has `updated_at` **and** `first_published` per job. The docs list `first_published` only on the single-job endpoint, but it was present in the list. Newest `updated_at` was 2026-12-09T07:13 ET. Default payload is 490 KB. `?content=true` raises it to 10.3 MB. | Live curl, plus the docs above | Detect new jobs by unseen `id` (with `first_published` as a cross-check) and edits by `updated_at`. Fetch the list without `content`, then fetch details only for new jobs. |
| 4d | Greenhouse: terms on third-party polling | **Unknown** | The docs contain no ToS clause on third-party GETs. robots.txt on boards-api disallows only `/embed/`. | https://boards-api.greenhouse.io/robots.txt | Nothing prohibits low-volume reads. Identify the client with a descriptive User-Agent. |
| 5a | Lever Postings API: rate limit and auth | **Partly true** | No auth for GET. The only documented limit is 2 application POSTs per second (429). **No GET limit is documented.** robots.txt: `Crawl-delay: 1`. No rate-limit headers. | https://github.com/lever/postings-api and https://api.lever.co/robots.txt | Space requests at least 1 s apart, per robots.txt. |
| 5b | Lever: caching and conditional requests | **Confirmed (observed)** | `ETag: W/"…"`, **no Cache-Control**, no Last-Modified. `If-None-Match` returned **304**. Palantir's full payload is 6.0 MB (308 postings). | Live curl of https://api.lever.co/v0/postings/palantir?mode=json | Conditional GETs are essential here because the full payloads are large. You can also page with `skip`/`limit`. |
| 5c | Lever: freshness and diff fields | **Partly true** | Appears live: no cache layer was seen and the newest `createdAt` was 2026-12-08 16:45 UTC. There is **`createdAt` (epoch ms) but no `updatedAt`**. The README also omits `createdAt`. | Live curl, plus the README | Diff by `id`. Detect edits with a hash of the text fields. Use `createdAt` for "new since". |
| 5d | Lever: terms on third-party polling | **Confirmed permissive** | README: "These jobs may be scraped by third parties." | https://github.com/lever/postings-api | Lever explicitly expects third-party reads. |
| 6a | Ashby posting API: rate limit and auth | **Unknown limit. No auth.** | The docs show a plain GET with no key. No rate limit is stated. The only documented parameter is `includeCompensation`. robots.txt returned "Unauthorized". | https://developers.ashbyhq.com/docs/public-job-posting-api | Be conservative because there is no published contract. |
| 6b | Ashby: caching and conditional requests | **Confirmed (observed)** | `cache-control: public, max-age=60, stale-while-revalidate=60`. Cloudflare `cf-cache-status: UPDATING/HIT`, `age: 75`. ETag present. `If-None-Match` returned **304**. No Last-Modified. Two ETags 13 s apart differed (a CDN revalidation). Payload is 3.4 MB raw or 297 KB gzipped, with descriptions always included. | Live curl of https://api.ashbyhq.com/posting-api/job-board/ramp | Data is at most about 1–2 minutes stale. Always send `Accept-Encoding: gzip` and `If-None-Match`. |
| 6c | Ashby: diff fields | **Partly true** | Each job has `publishedAt` ("when the job was last published"). There is **no `updatedAt`**. Newest was 2026-12-08T23:04Z. | Docs and live curl | Diff by `id`. Note that `publishedAt` resets when a job is republished. Detect edits with a content hash. |
| 6d | Ashby: terms on third-party polling | **Unknown** | The docs only say customers "can use this data to populate" their careers page. The customer ToS does not address public-board reads. | https://www.ashbyhq.com/terms | There is no explicit permission. Keep volume low. |
| 7a | SmartRecruiters public postings | **Works without auth. Docs conflict. robots.txt disallows.** | The live GET `/v1/companies/{id}/postings` needed no key and returned 200. The Posting API page says API key or OAuth, but the customer-overview page says the endpoint is accessible without auth. ETag returned 304. No Cache-Control. `releasedDate` was 4 min old, so the data is live. **robots.txt: `User-agent: * Disallow: /`, allowing `/v1/companies/` only for LinkedInBot.** | https://developers.smartrecruiters.com/docs/posting-api, https://developers.smartrecruiters.com/docs/customer-overview, https://api.smartrecruiters.com/robots.txt | Usable, but robots.txt signals "not for general bots". Poll only the specific target companies, rarely (daily), or have the user open those boards manually. |
| 7b | Workable public jobs | **Works without auth. Partly documented.** | `www.workable.com/api/accounts/{slug}?details=true` (documented in the help center) redirects 302 to `apply.workable.com/api/v1/widget/accounts/{slug}`, which returns `published_on` and `created_at` as dates only. **No ETag, no Cache-Control.** The `v3 …/jobs` POST works but is undocumented. robots.txt allows everything (`ai-input=yes`). | https://help.workable.com/hc/en-us/articles/115012771647 and https://workable.readme.io/docs/jobs-1 | No conditional requests are possible, so diff by `shortcode` and hash. Dates have day granularity, so daily polling is enough. |

## Recommended polling and politeness

- **Discovery** of which companies to track is separate from **monitoring**. Use SerpApi's free tier (250/mo, Google Jobs) or JSearch BASIC (200 pages/mo) for a few daily discovery queries. Extract ATS board tokens from the apply URLs (boards.greenhouse.io/X, jobs.lever.co/X, jobs.ashbyhq.com/X), then monitor those boards directly for free.
- **Cadence:** poll each Greenhouse, Lever and Ashby board every **6 h**, with jitter of ±30 min. Poll SmartRecruiters and Workable boards **once a day**. None of these feeds needs sub-hour polling for a single job seeker. All three main APIs serve live or near-live data, with Ashby at most about 2 min stale.
- **Conditional GETs:** send `If-None-Match` with the stored ETag on Greenhouse, Lever, Ashby and SmartRecruiters. All four returned 304. Also send `Accept-Encoding: gzip` and a descriptive `User-Agent` with a contact URL.
- **Concurrency:** make one request at a time per host, at least 1 s apart. That interval is Lever's robots `Crawl-delay`; use it for every host. On 429 or 5xx, honor `Retry-After` if present, otherwise back off exponentially (1 m, 5 m, 30 m) and skip the board until the next cycle. After repeated 404s, mark the board as moved.
- **Diffing:** key on (ats, board, job id). New = unseen id. Removed = id missing in 2 consecutive successful fetches. Edited = Greenhouse `updated_at` changed, or a content hash changed for Lever, Ashby and Workable. Fetch full descriptions only for new or edited jobs. For example, Greenhouse `/jobs/{id}` is far cheaper than `?content=true` at 10 MB.
- **Load estimate:** 50 boards × 4 polls/day = 200 requests/day, mostly 304s. That is negligible for every provider.

## Raw headers observed (2026-12-09, from macOS curl, UA `job-agent-research/0.1`)

### Greenhouse: `GET https://boards-api.greenhouse.io/v1/boards/anthropic/jobs` (15:02:57 UTC)
```
HTTP/2 200
content-type: application/json
content-length: 489547
x-farm-id: us
vary: Origin, Accept-Encoding
etag: W/"71cb8fff42c41d5ea6dfb2e7a376626c"
cache-control: max-age=0, private, must-revalidate
x-request-id: ca23d0d8-0b8c-4fad-b710-895ce9dc5265
x-runtime: 0.013721
x-xss-protection: 1; mode=block
x-download-options: noopen
x-envoy-upstream-service-time: 15
strict-transport-security: max-age=31536000; includeSubDomains
x-sigsci-request-id: 6b196da1dd4afb2536d8c368
date: Wed, 09 Dec 2026 15:02:56 GMT
server: istio-envoy
x-cache: Miss from cloudfront
via: 1.1 cbc24fc015944f60fff0a495ec6d86c0.cloudfront.net (CloudFront)
x-amz-cf-pop: IAD61-P3
```
Same request with `If-None-Match: W/"71cb8fff42c41d5ea6dfb2e7a376626c"` → `status=304 size=0`.

### Greenhouse: `GET https://boards-api.greenhouse.io/v1/boards/airbnb/jobs`
```
HTTP/2 200
content-type: application/json
content-length: 143615
vary: Origin, Accept-Encoding
etag: W/"3431bc937a554b355372934f96ccbee5"
cache-control: max-age=0, private, must-revalidate
x-runtime: 0.011434
server: istio-envoy
x-cache: Miss from cloudfront
via: 1.1 6fc72fa6c2eb32c52ac1d02c16e75776.cloudfront.net (CloudFront)
```
Job keys in the list response: `absolute_url, application_deadline, company_name, data_compliance, first_published, id, internal_job_id, language, location, metadata, requisition_id, title, updated_at`; `meta.total` = 681 for anthropic.

### Lever: `GET https://api.lever.co/v0/postings/palantir?mode=json`
```
HTTP/1.1 200 OK
Date: Wed, 09 Dec 2026 15:03:18 GMT
Content-Type: application/json; charset=utf-8
Content-Length: 5991404
Connection: keep-alive
Strict-Transport-Security: max-age=15552000; includeSubDomains
X-Content-Type-Options: nosniff
X-XSS-Protection: 1; mode=block
X-Stream-Path: dapi
ETag: W/"5b6bec-KMbDEa6uiP49Xxz8XoIf8YaGVcg"
Vary: Accept-Encoding
```
Conditional request:
```
HTTP/1.1 304 Not Modified
Date: Wed, 09 Dec 2026 15:03:30 GMT
ETag: W/"5b6bec-KMbDEa6uiP49Xxz8XoIf8YaGVcg"
```
Posting keys: `additional, additionalPlain, applyUrl, categories, country, createdAt, description, descriptionBody, descriptionBodyPlain, descriptionPlain, hostedUrl, id, lists, opening, openingPlain, text, workplaceType` (no `updatedAt`). robots.txt: `User-agent: * / Allow: / / Crawl-delay: 1`.

### Ashby: `GET https://api.ashbyhq.com/posting-api/job-board/ramp?includeCompensation=true`
```
HTTP/2 200
date: Wed, 09 Dec 2026 15:03:19 GMT
content-type: application/json; charset=utf-8
content-length: 3401399
x-ashby-request-id: 01M9CSXQ3GQ4467KXK8V04Q77F
access-control-allow-origin: *
cache-control: public, max-age=60, stale-while-revalidate=60
etag: W/"job-board:5b9df877da39316afe8225b28409492c62adcc77ad0d8f214eaace17cc2ff125"
age: 75
cf-cache-status: UPDATING
server: cloudflare
```
Conditional request (without the query param, 15:03:31):
```
HTTP/2 304
age: 35
cache-control: public, max-age=60, stale-while-revalidate=60
etag: W/"job-board:9f4c2a16337d6ff418fc4c901dd6eed5c49d9ee7548a24fc1d8873973f3b870e"
cf-cache-status: HIT
```
Job keys: `address, applyUrl, department, descriptionHtml, descriptionPlain, employmentType, id, isListed, isRemote, jobUrl, location, publishedAt, secondaryLocations, team, title, workplaceType` (no `updatedAt`). Gzipped transfer: 297,088 bytes.

### SmartRecruiters: `GET https://api.smartrecruiters.com/v1/companies/BoschGroup/postings?limit=1`
```
HTTP/2 200
content-type: application/json; charset=utf-8
server: cloudflare
set-cookie: AWSALB=…; set-cookie: AWSALBCORS=…
cf-cache-status: DYNAMIC
vary: Accept-Encoding
access-control-allow-origin: *
etag: W/"c11-ZyXzKVRICYNGIsbbicM8RTpwrsQ"
x-envoy-upstream-service-time: 59
```
`If-None-Match` → 304. Posting keys: `company, customField, defaultJobAd, department, experienceLevel, function, id, industry, jobAdId, language, location, name, ref, refNumber, releasedDate, typeOfEmployment, uuid, visibility`. Newest `releasedDate` 2026-12-09T14:59:34Z, about 4 min before the fetch. totalFound = 5092.

### Workable: `GET https://apply.workable.com/api/v1/widget/accounts/huggingface`
```
HTTP/2 200
content-type: application/json; charset=utf-8
vary: Accept-Encoding, Origin
access-control-allow-origin: *
content-disposition: inline; filename=results.json
server: cloudflare
cf-cache-status: DYNAMIC
set-cookie: wmc=…; set-cookie: __cf_bm=…
```
(No ETag, no Cache-Control, no Last-Modified.) `https://www.workable.com/api/accounts/huggingface?details=true` → `302 location: https://apply.workable.com/api/v1/widget/accounts/huggingface?details=true`. Job keys: `application_url, city, code, country, created_at, department, education, employment_type, experience, function, industry, locations, published_on, shortcode, shortlink, state, telecommuting, title, url` (dates only, e.g. `2026-05-29`).

## Caveats
- SearchAPI's free-tier renewal and its caching behavior are not stated on any SearchAPI page I could reach. Confirm in the dashboard after sign-up.
- Greenhouse returned `first_published` in the list response even though its docs list it only on the single-job endpoint. Don't rely on it without a fallback.
- No provider publishes a numeric GET rate limit for these public board endpoints. The cadence above is a politeness choice, not a documented ceiling.
