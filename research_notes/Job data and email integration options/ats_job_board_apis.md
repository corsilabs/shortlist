# ATS Public Job Board / Postings APIs (as a first-party job source) and Candidate-Side Application Submission — state as of Dec 2026

Research date: 2026-12-09. Primary sources = vendor developer docs (Greenhouse, Lever, Ashby, SmartRecruiters) and vendor help centers. Secondary sources (cavuno.com survey, dev.to posts, Apify actor listings) are flagged as such.

## Greenhouse Job Board API (boards-api.greenhouse.io): list, detail with questions, and application POST

### Takeaway
Greenhouse offers a fully public, unauthenticated GET API for listing jobs and getting job detail including the full application question set (`questions=true`). The application POST endpoint on the same API requires the employer's Job Board API key (HTTP Basic, Base64), so a candidate cannot submit through it.

### Cited Findings
- Docs moved: `developers.greenhouse.io/job-board.html` now 301-redirects to `docs.greenhouse.io/job-board.html`. — [Greenhouse Job Board API docs](https://docs.greenhouse.io/job-board.html)
- Base URL `https://boards-api.greenhouse.io/v1/`. Every endpoint is keyed by `{board_token}` (the job board URL token). — [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html)
- List jobs: `GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs`. Add `?content=true` to include full description, departments, and offices per job. — [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html)
- Job detail: `GET https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs/{job_id}`. `questions=true` returns application questions, location questions, compliance (EEOC) questions, and demographic questions. `pay_transparency=true` returns pay ranges. — [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html)
- Fields: title, location, content (HTML description), departments, offices, updated_at, first_published, absolute_url (the hosted apply page), questions. `compliance` and `data_compliance` objects appear when EEOC or GDPR consent are enabled. — [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html)
- Other GET endpoints: `/boards/{board_token}` (org name and board content), `/departments`, `/departments/{id}`, `/offices`, `/offices/{id}`. Both accept `render_as=list|tree`. — [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html)
- Application POST: `POST https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs/{id}` (multipart or JSON). The docs say only this endpoint needs authentication: the employer's Job Board API key goes in HTTP Basic Auth as the username with no password, and "Job Board API Key must be Base64 encoded." — [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html)
- Greenhouse tells employers the Basic Auth token is a secret, says "Any form posts should be proxied by your own servers," and recommends the Embedded Job Application over custom forms. Greenhouse does not enforce required fields on this POST; the client has to validate them. — [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html)
- Rate limits are not quantified: "Requests may be rate limited for security and traffic reasons." The docs page has no terms-of-use section. — [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html)
- A third-party survey (Oct 2026) confirms GETs work with no auth and that the API has no native search or filtering. — [Cavuno: ATS public job posting APIs (secondary)](https://cavuno.com/blog/ats-platforms-public-job-posting-apis.md)

### Inferences
- `questions=true` is very useful to an agent: it can pre-draft answers to each employer's custom questions and then hand off to the human at `absolute_url`.
- Programmatic submission is only possible with a key the employer holds, so there is no legitimate candidate-side submission path.

### Gaps
- No specific numeric rate limit is published.
- I did not find a Greenhouse ToS clause that explicitly bans candidate-side bots or scraping of the public board API (the search covered greenhouse.com/legal and the MyGreenhouse user agreement but did not surface such a clause).

## Lever Postings API (api.lever.co/v0/postings): list and apply

### Takeaway
Lever's list and detail GETs are public and unauthenticated (global and EU hosts). The apply POST needs an API key that only an employer Super Admin can generate, and it is rate-limited to 2 req/s.

### Cited Findings
- List: `GET https://api.lever.co/v0/postings/{SITE}`. EU: `https://api.eu.lever.co/v0/postings/{SITE}`. Params: `mode=json|iframe|html`, `skip`, `limit`, `location`, `commitment`, `team`, `department`, `level`, `group`. Filters are case-sensitive and multiple values are OR'ed. — [lever/postings-api (GitHub)](https://github.com/lever/postings-api)
- Single posting: `GET /v0/postings/{SITE}/{POSTING-ID}`. — [lever/postings-api](https://github.com/lever/postings-api)
- Fields include id, text (title), categories (location/commitment/team/department), country, description (styled and plain), lists, additional, hostedUrl, applyUrl, workplaceType, salaryRange, salaryDescription. The README does not list `createdAt`, although JSON responses commonly include it (unverified here). — [lever/postings-api](https://github.com/lever/postings-api)
- Apply: `POST /v0/postings/{SITE}/{POSTING-ID}?key=APIKEY`. "you need an API key, which a Super Admin of your account can generate." Name and email are required; resumes require multipart. — [lever/postings-api](https://github.com/lever/postings-api)
- Rate limit: 429 when application POSTs exceed 2 per second, and "This rate limit may also be changed without warning." — [lever/postings-api](https://github.com/lever/postings-api)
- Lever states published postings are public and "These jobs may be scraped by third parties." The API has no full-text search, internal postings, or custom questions. — [lever/postings-api](https://github.com/lever/postings-api)
- No deprecation notice appears on the README. — [lever/postings-api](https://github.com/lever/postings-api)

### Inferences
- Lever explicitly accepts third-party scraping of public postings, which makes it the most clearly sanctioned read source.
- The postings API does not expose custom application questions, so an agent can't pre-draft answers for Lever the way it can with Greenhouse.

### Gaps
- No published GET rate limit.
- I found no Lever documentation on CAPTCHA or hCaptcha for hosted apply forms.

## Ashby, SmartRecruiters, Workable, Recruitee, BambooHR, JazzHR, Teamtailor, Personio, Rippling, iCIMS, Taleo, Workday

### Takeaway
Most modern SMB and mid-market ATS expose an unauthenticated read feed: Ashby, SmartRecruiters, Workable, Recruitee, Personio (XML), Teamtailor (RSS), and Lever and Greenhouse above. BambooHR, Rippling, and Workday have working but undocumented, unsupported endpoints. iCIMS and JazzHR require employer credentials, and I found nothing on Taleo. Every application-submit endpoint found requires employer credentials.

### Cited Findings
**Ashby (documented, public)**
- `GET https://api.ashbyhq.com/posting-api/job-board/{JOB_BOARD_NAME}?includeCompensation=true`. The name is the last path segment of `https://jobs.ashbyhq.com/{name}`. The doc mentions no auth. — [Ashby public job posting API](https://developers.ashbyhq.com/docs/public-job-posting-api)
- Fields: title, location, secondaryLocations, address, department, team, isListed (if false, the job is direct-link only), descriptionHtml/descriptionPlain, publishedAt, workplaceType (OnSite/Remote/Hybrid), isRemote, employmentType, jobUrl, applyUrl, and compensation (only with includeCompensation=true). No rate limits are documented. — [Ashby public job posting API](https://developers.ashbyhq.com/docs/public-job-posting-api)
- Submit: `POST https://api.ashbyhq.com/applicationForm.submit` uses BasicAuth and "Requires the `candidatesWrite` permission," which is an employer API-key permission. — [Ashby applicationForm.submit reference](https://developers.ashbyhq.com/reference/applicationformsubmit)

**SmartRecruiters (documented, public for PUBLIC postings)**
- `GET https://api.smartrecruiters.com/v1/companies/{companyIdentifier}/postings` lists an empty (no-auth) security option alongside `x-smarttoken` API key and OAuth. The `internal_postings_read` scope is needed only for `destination=INTERNAL|INTERNAL_OR_PUBLIC`. Params: q, limit (max 100), offset, destination, locationType, country/region/city, department, releasedAfter, language, customField. — [SmartRecruiters List postings reference](https://developers.smartrecruiters.com/reference/v1listpostings.md)
- Fields: id, uuid, name, releasedDate, refNumber, ref, company, location (incl. remote/hybrid, lat/long), industry, department, function, typeOfEmployment, experienceLevel, customField, language. The detail endpoint `/postings/{postingId}` has the description. — [SmartRecruiters reference](https://developers.smartrecruiters.com/reference/v1listpostings.md); detail call needed for description and apply URL per [Cavuno (secondary)](https://cavuno.com/blog/ats-platforms-public-job-posting-apis.md)
- Conflict: SmartRecruiters' Posting API overview says the "Public Posting API supports both API Key and OAuth 2.0 Client Credentials authentication," while the endpoint reference lists no-auth as allowed. Cavuno's Oct 2026 test got public postings with no auth. — [SmartRecruiters Posting API overview](https://developers.smartrecruiters.com/docs/posting-api) vs [reference](https://developers.smartrecruiters.com/reference/v1listpostings.md)

**Workable (public, semi-documented)**
- `GET https://www.workable.com/api/accounts/{subdomain}?details=true` with `/locations` and `/departments` sub-paths. It may redirect to `https://apply.workable.com/api/v1/widget/accounts/{subdomain}`. No auth. — [Cavuno (secondary)](https://cavuno.com/blog/ats-platforms-public-job-posting-apis.md); [dev.to Workable public jobs API (secondary)](https://dev.to/zsevic/integration-with-workable-public-jobs-api-3nk4)
- The full v3 API (`https://{subdomain}.workable.com/spi/v3/`) requires an employer bearer token. — [Workable API docs](https://workable.readme.io/docs/jobs-1)

**Recruitee / Personio / Teamtailor (public feeds)**
- Recruitee: `GET https://{company}.recruitee.com/api/offers/` (JSON, no auth). Fields include careers_url, careers_apply_url, department, and remote flag. — [Cavuno (secondary)](https://cavuno.com/blog/ats-platforms-public-job-posting-apis.md)
- Personio: `GET https://{company}.jobs.personio.de/xml?language=en` (XML, no auth). The employer must activate the feed, and some accounts use `.com`. — [Cavuno (secondary)](https://cavuno.com/blog/ats-platforms-public-job-posting-apis.md)
- Teamtailor: `GET https://{company}.teamtailor.com/jobs.rss?per_page=200` (RSS, no auth, 100 per page by default, `offset` for paging). Teamtailor's JSON API needs an employer-created key. — [Cavuno (secondary)](https://cavuno.com/blog/ats-platforms-public-job-posting-apis.md)

**Undocumented but functional (not vendor-supported)**
- BambooHR: `https://{company}.bamboohr.com/careers/list` (JSON). Description and pay are at `/careers/{id}/detail`. — [Cavuno (secondary)](https://cavuno.com/blog/ats-platforms-public-job-posting-apis.md)
- Rippling: `https://api.rippling.com/platform/api/ats/v1/board/{slug}/jobs`, a thin list with no description or dates. — [Cavuno (secondary)](https://cavuno.com/blog/ats-platforms-public-job-posting-apis.md)
- Workday: `POST https://{tenant}.wd{N}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs` with JSON body `{limit, offset, searchText, appliedFacets}`. A limit above 20 returns 400 (or 0 rows by other reports). Dates are relative ("Posted Today"). The detail endpoint is the site base plus `externalPath`. Behavior varies by tenant. — [Cavuno (secondary)](https://cavuno.com/blog/ats-platforms-public-job-posting-apis.md); [dev.to: Workday job boards have a JSON API (secondary)](https://dev.to/udaninn/workday-job-boards-have-a-json-api-too-its-just-better-hidden-23fl); [dev.to: Workday total=0 on page two (secondary)](https://dev.to/glitchbound/workdays-job-api-tells-you-there-are-2000-jobs-then-says-0-on-page-two-2c8e)
- Workday quirk: the total count appears only on the first page, and later pages report `total: 0`, so pagination must not stop on total alone. Also, a scraper vendor reports that Workday bot management blocks plain HTTP clients on many tenants. — [dev.to glitchbound (secondary)](https://dev.to/glitchbound/workdays-job-api-tells-you-there-are-2000-jobs-then-says-0-on-page-two-2c8e); [Apify Workday scraper listing (secondary)](https://apify.com/bovi/workday-jobs-scraper.md)
- Other no-auth feeds: Breezy (`{company}.breezy.hr/json`), Pinpoint (`{company}.pinpointhq.com/postings.json`), Gem (`api.gem.com/job_board/v0/{board}/job_posts/`), Polymer, Manatal. — [Cavuno (secondary)](https://cavuno.com/blog/ats-platforms-public-job-posting-apis.md)

**Credentialed only**
- iCIMS: standard XML job-board feed requires iCIMS approval plus OAuth 2.0. JazzHR: employer API key. Comeet, JOIN, Zoho Recruit, and Dover also require employer tokens. — [Cavuno (secondary)](https://cavuno.com/blog/ats-platforms-public-job-posting-apis.md)

### Inferences
- In practice the agent can cover Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Recruitee, Personio, and Teamtailor with simple GET adapters. Workday is reachable but fragile (POST, 20-row pages, bot management, unofficial). Enterprise iCIMS and Taleo boards are effectively closed to first-party reads without scraping HTML.
- Treat undocumented endpoints (Workday CXS, BambooHR, Rippling) as liable to change without notice. Their use rests on site terms, not on an API license.

### Gaps
- Taleo (Oracle): I found no current source on a public endpoint. Its career sites (`*.taleo.net/careersection/...`) are HTML/JS, and I found no documented JSON feed.
- I did not find official Workday documentation or terms covering the CXS endpoints. No vendor statement either sanctions or prohibits their use.
- Personio, Recruitee, Teamtailor, BambooHR, and Rippling details rest on one secondary survey (Cavuno, updated Oct 29, 2026) and were not checked against vendor docs.

## Which ATS cover the most tech-company openings (market share)?

### Takeaway
No tech-sector-specific, methodology-disclosed share data was found. Across broad non-Fortune-500 samples, Greenhouse, Workday, Lever, and iCIMS lead. Workday dominates the Fortune 500, and Ashby is the fastest-growing in startup and recruiter samples.

### Cited Findings
- Jobscan sample of 13,000+ non-Fortune-500 companies: Greenhouse 19.0%, Workday 17.5%, Lever 15.6%, iCIMS 14.4%. Over 40% of the Fortune 500 use Workday. — [Geekflare ATS stats 2026 (citing Jobscan; secondary)](https://geekflare.com/guides/ats-stats/)
- By revenue share, iCIMS was ranked #1 with 11% by APPS RUN THE WORLD (vendor press release). — [iCIMS newsroom](https://www.icims.com/company/newsroom/appsruntheworld2025/)
- In Pin's recruiter-usage sample (June 2026; recruiting firms and in-house teams, not tech-specific), Ashby leads at 15.6%, Greenhouse is 5.2%, and Lever is 1.5%. Ashby rises to 27.0% at teams with 6+ seats. — [Pin ATS market share report](https://www.pin.com/blog/ats-market-share-report)
- Ashby is described as the fastest climber, with Lever losing ground (trend claim, sample unclear). — [Voronoi: ATS by market share (secondary)](https://www.voronoiapp.com/technology/Applicant-Tracking-Systems-by-Market-Share-7625)

### Inferences
- For a tech-focused job agent, Greenhouse plus Lever plus Ashby probably cover most startup and growth-stage tech roles, and Workday is needed for big tech and enterprise. This is an inference from the mixed samples above, not a measured figure.

### Gaps
- No source gives share by number of tech job openings, which is the metric that matters. Samples differ (companies vs recruiters vs revenue), so the figures are not comparable.

## How to build company → ATS board-token mappings

### Takeaway
The board token is the slug in the hosted board URL. People discover tokens by querying the Common Crawl URL index for ATS host patterns and validating each slug against the public API. Open-source aggregators and many commercial Apify actors already do this.

### Cited Findings
- Token definition: Greenhouse `boards.greenhouse.io/{token}` / `job-boards.greenhouse.io/{token}`; Lever `jobs.lever.co/{site}`; Ashby `jobs.ashbyhq.com/{name}`. — [Ashby docs](https://developers.ashbyhq.com/docs/public-job-posting-api); [Greenhouse docs](https://docs.greenhouse.io/job-board.html)
- Case sensitivity: Greenhouse and Ashby tokens are case-insensitive, while Lever's are case-sensitive (per a scraper vendor). — [Apify ATS jobs-by-stack listing (secondary)](https://apify.com/yasaslive/jobs-by-stack.md)
- Common Crawl method: one tool queried the public CC URL index (CC-MAIN-2026-25 and -21) for `boards.greenhouse.io/*`, `jobs.ashbyhq.com/*`, etc., extracted tokens, then "confirmed every board live against its own public JSON API, keeping only boards returning at least one open job." — [Apify wickfeed ATS company discovery (secondary)](https://apify.com/wickfeed/ats-company-discovery.md)
- Open source: Feashliaa/job-board-aggregator (MIT code) indexes 1M+ positions from 20,000+ companies across Greenhouse, Lever, Ashby, Workable, and others, refreshed daily via GitHub Actions. Commercial use of its datasets needs permission. — [ecosyste.ms entry for feashliaa/job-board-aggregator](https://awesome.ecosyste.ms/projects/github.com%2Ffeashliaa%2Fjob-board-aggregator)
- Domain-to-ATS finders exist as commercial actors, e.g. "Company Job Board Finder — Domain to ATS & Careers." — [Apify ats-finder (secondary)](https://apify.com/dev_web_col/ats-finder)
- Pitfall: companies on custom domains (e.g. Teamtailor custom domains) may not be detectable from the domain alone, and employers can disable feeds (404/empty). — [Apify European ATS actor (secondary)](https://apify.com/belgair/european-ats-jobs)

### Inferences
- A cheap pipeline: (1) for a target company, fetch its careers page and regex for `greenhouse.io`, `lever.co`, `ashbyhq.com`, `myworkdayjobs.com`, `smartrecruiters.com`, `workable.com`, `recruitee.com`, `personio`, `teamtailor`; (2) optionally seed with a Common Crawl CDX query per host pattern; (3) validate with one GET to the public API.
- Commercial tech-detection services (TheirStack, BuiltWith, Wappalyzer) are an alternative, but I didn't verify their ATS coverage or pricing here.

### Gaps
- I found no maintained, canonical open-source list of board tokens on GitHub (only the aggregator above). TheirStack and BuiltWith ATS-detection specifics were not researched within budget.

## ToS and anti-bot measures on the candidate side

### Takeaway
ATS vendors actively defend hosted apply forms. Greenhouse uses invisible reCAPTCHA with a fallback challenge, spam and IP blocklists, and third-party fraud scoring. Workable uses WAF, rate limiting, bot management, CAPTCHA, and tags "AI-assisted" applications that employers can filter out. Recruitee offers CAPTCHA on careers-site forms. I found no explicit vendor ToS clause on candidate auto-apply bots, so the controls are technical rather than contractual in what I found.

### Cited Findings
- Greenhouse uses Google reCAPTCHA "to help keep robots and spammers from easily applying to jobs." Users may get invisible reCAPTCHA or be asked to verify their email, and admins can set spam sensitivity per board. — [Greenhouse support: reCAPTCHA on job boards](https://support.greenhouse.io/hc/en-us/articles/115005448066)
- Since Sept 2023, a candidate who fails invisible reCAPTCHA is shown a captcha test. — [Greenhouse Release Notes 2023-09-08](https://support.greenhouse.io/hc/en-us/articles/18529082909979-Release-Notes-2023-September-8)
- Greenhouse has org-level spam and IP blocklists that can auto-reject at intake and run before fraud checks. Fraud Detection (Real Talent) produces risk reports from device and contact signals via third-party IPQualityScore, flagging anonymization or impersonation. It does not auto-reject. — [Greenhouse Fraud Detection & Spam Blocklist FAQ](https://support.greenhouse.io/hc/en-us/articles/45397232315035-Fraud-Detection-and-Spam-Blocklist-Security-Privacy-FAQ)
- Workable flags AI-assisted applications by "analyzing application metadata and identifying patterns commonly associated with automated application tools," and replaces system-generated emails with the real one from the resume. Employers can include or exclude these candidates in filters. Defenses include a WAF, IP reputation, browser integrity checks, "Rate limiting, bot management, and CAPTCHA for suspicious traffic." — [Workable help: Managing AI-generated and automated job applications](https://help.workable.com/hc/en-us/articles/35293126257815-Managing-AI-generated-and-automated-job-applications)
- Recruitee lets employers add CAPTCHA to careers-site apply forms and warns that disabling it increases spam and fake profiles. CAPTCHA applies to careers-site forms, not to applications sent via its API or job widget. — [Recruitee help: add CAPTCHA](https://support.recruitee.com/en/articles/6929909-add-captcha-to-your-application-forms)
- Lever's API apply endpoint is rate-limited to 2 POST/s and needs an employer key. — [lever/postings-api](https://github.com/lever/postings-api)

### Inferences
- An agent that drives hosted forms headlessly would likely trip reCAPTCHA or fraud signals (anonymized IPs, disposable emails), and its applications may be tagged or filtered as "AI-assisted." Beyond the ToS question, this is reputational risk to the candidate.
- CAPTCHA bypass is out of bounds both ethically and per these vendors' controls. A human-in-the-loop final click is the safe design.

### Gaps
- I did not locate Lever's or Ashby's candidate-facing terms or CAPTCHA specifics. A specific Greenhouse ToS clause banning automated applications was not found (it may exist in the full ToS or customer MSA).
- Workday career sites' terms on automated access were not retrieved.

## Implication check: is candidate-side automated submission available via official API anywhere?

### Takeaway
No. Every documented application-submit endpoint found (Greenhouse, Lever, Ashby, plus credentialed-only ATS like SmartRecruiters, iCIMS, JazzHR, Workable v3) requires the employer's private API key or OAuth credentials. Candidates can only apply through the hosted apply URL, which is protected by CAPTCHA and fraud tooling.

### Cited Findings
- Greenhouse: the application POST requires the employer's Base64 Job Board API key, and Greenhouse tells employers to keep it server-side. — [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html)
- Lever: apply needs "an API key, which a Super Admin of your account can generate." — [lever/postings-api](https://github.com/lever/postings-api)
- Ashby: `applicationForm.submit` requires the `candidatesWrite` permission (employer API key, BasicAuth). — [Ashby reference](https://developers.ashbyhq.com/reference/applicationformsubmit)
- Workable v3, iCIMS, JazzHR, and the Teamtailor JSON API all require employer tokens or approval. — [Workable API docs](https://workable.readme.io/docs/jobs-1); [Cavuno (secondary)](https://cavuno.com/blog/ats-platforms-public-job-posting-apis.md)
- An Oct 2026 survey of public ATS APIs documents no candidate submission API and recommends sending candidates to the original apply URL. — [Cavuno (secondary)](https://cavuno.com/blog/ats-platforms-public-job-posting-apis.md)

### Inferences
- Recommended architecture: use public read APIs for discovery, matching, and pre-drafting answers (Greenhouse `questions=true` is the richest), then open the official `absolute_url`/`applyUrl`/`hostedUrl` for the human to review and submit. Track status via email rather than ATS APIs.
- Submit endpoints sometimes appear reachable from embedded forms because the employer proxies them. Using an employer's key extracted from a page would be unauthorized and is not a viable path.

### Gaps
- I found no vendor program (as of Dec 2026) that grants candidates or candidate-side agents an official apply API. This absence was not explicitly confirmed by any vendor statement.
