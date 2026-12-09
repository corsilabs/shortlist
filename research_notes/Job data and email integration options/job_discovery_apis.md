# Job Discovery / Job Search APIs for a Personal Job-Application Agent (as of Dec 2026)

Research date: 2026-12-09. Prices are what the vendor pages showed when fetched today unless flagged. "Search" = one API call; "job" = one posting record. Vendors bill on different units, so compare carefully.

## SearchAPI.io: job engines, free tier, paid plans, per-request cost, results per request

### Takeaway
SearchAPI.io offers a broad set of job engines: Google Jobs (plus Google Jobs Listing), LinkedIn Jobs (plus Job Details), Indeed Jobs, ZipRecruiter, Greenhouse Jobs, Glassdoor, Naukri, HelloWork and BDjobs. The free tier is a single grant of 100 searches at sign-up. After that the cheapest plan is $40/month for 10,000 searches ($0.004 each), which covers 1,000–5,000 searches/month with room to spare. One Google Jobs search returns one page of about 10 postings, with a full description and apply links but no structured salary field.

### Cited Findings
- **Free tier:** 100 free searches on sign-up, no credit card. The page does not say the allowance renews monthly, so treat it as a one-time trial. — [SearchAPI pricing](https://www.searchapi.io/pricing)
- **Paid plans (monthly):** Developer $40 for 10,000 searches ($4/1k, $0.004/search). Production $100 for 35,000 ($3/1k). BigData $250 for 100,000 ($2.5/1k). Scale $500 for 250,000 ($2/1k). Higher "Octo" tiers run up to $5,000 for 5M. — [SearchAPI pricing](https://www.searchapi.io/pricing)
- **Rate limit:** Up to 20% of the plan's monthly searches per hour (Developer works out to about 2,000/hour). — [SearchAPI pricing](https://www.searchapi.io/pricing)
- **Billing:** Failed requests are free; you pay only for successful searches. The page does not mention cached-request handling. — [SearchAPI pricing](https://www.searchapi.io/pricing)
- **Job engines in the "Jobs & people" category:** Google Jobs API, LinkedIn Jobs API, Indeed Search API (jobs, company reviews, salaries), ZipRecruiter Search API, Greenhouse Jobs API, Glassdoor API (reviews/ratings), Naukri Jobs API, HelloWork Jobs API, BDjobs Jobs API. — [SearchAPI pricing](https://www.searchapi.io/pricing)
- **Docs sidebar engines:** Indeed Jobs, Indeed Company Reviews/Salaries, Greenhouse Jobs, ZipRecruiter Jobs/Job Details/Company Profile, LinkedIn Jobs, LinkedIn Job Details, Naukri, HelloWork, BDjobs, and Google Jobs Listing (detail lookup by `job_id`). — [SearchAPI Google Jobs docs](https://www.searchapi.io/docs/google-jobs)
- **Google Jobs response fields:** `title`, `company_name`, `location`, `via` (source board), `description` (full posting text), `job_highlights`, `extensions`/`detected_extensions` (including `posted_at` as relative text such as "1 day ago", schedule, health insurance), `apply_link` (single URL), `apply_links` (list of `{link, source}`), `sharing_link`, `job_id`. No dedicated salary field appears in the sample; salary has to be parsed from the description. Pagination uses `next_page_token`. — [SearchAPI Google Jobs docs](https://www.searchapi.io/docs/google-jobs)

### Inferences
- At 1,000–5,000 searches/month the cost is a flat $40/month (Developer plan); 5,000 searches uses half the quota. At about 10 postings per Google Jobs page, 5,000 searches yields roughly 50,000 raw (heavily duplicated) postings.
- `apply_links` usually mixes aggregator links (LinkedIn, Indeed, ZipRecruiter) with, sometimes, the employer's careers/ATS page. The agent should prefer the link whose domain matches the employer or a known ATS (greenhouse.io, lever.co, myworkdayjobs.com, ashbyhq.com).
- Its LinkedIn and Indeed engines are scrapes of those sites; see the ToS section below.
- SearchAPI is cheaper per search than SerpApi at small paid volume ($40 for 10k vs SerpApi's $75 for 5k), but SerpApi has a recurring free tier.

### Gaps
- No per-request result count is documented for the LinkedIn Jobs, Indeed Jobs or ZipRecruiter engines. The Google Jobs docs show a `jobs` array but state no count; about 10 is inferred from Google's page size, which SerpApi documents.
- Not confirmed whether the 100 free searches renew monthly. The page wording ("on sign-up") suggests they do not.
- SearchAPI's legal / ToS position on its LinkedIn and Indeed scraping was not reviewed.

## SerpApi (Google Jobs and others)

### Takeaway
SerpApi has the best recurring free tier among the SERP-style APIs: 250 searches/month, 50/hour. Its Google Jobs API returns up to 10 postings per page, with `apply_options` and structured `detected_extensions.salary` / `posted_at`. At 1,000 searches the Starter plan costs $25/month; at 5,000 the Developer plan costs $75/month.

### Cited Findings
- **Plans:** Free $0 for 250 searches/month at 50/hour. Starter $25 for 1,000 at 200/hour. Developer $75 for 5,000 at 1,000/hour. Production $150 for 15,000 at 3,000/hour. Big Data $275 for 30,000. — [SerpApi pricing](https://serpapi.com/pricing)
- **Billing:** Only successful searches count. Cached, errored and failed searches are free, and the number of results does not affect the count. — [SerpApi pricing](https://serpapi.com/pricing)
- **U.S. Legal Shield:** Up to $2M coverage for scraping/parsing of search engine data, on Production plans and above only (not Free/Starter/Developer), conditional on lawful use. — [SerpApi pricing](https://serpapi.com/pricing)
- **Google Jobs page size and pagination:** "Up to 10 results are returned per page." Pagination is via `next_page_token`; Google discontinued the `start` offset. — [SerpApi Google Jobs API](https://serpapi.com/google-jobs-api)
- **Google Jobs fields:** `title`, `company_name`, `location`, `via`, `share_link`, `extensions`, `detected_extensions` (`posted_at`, `salary`, `schedule_type`, benefit flags), `description`, `job_highlights`, `apply_options` (list of `{title, link}`, e.g. "Indeed"), `job_id`. — [SerpApi Google Jobs API](https://serpapi.com/google-jobs-api)

### Inferences
- A hobby agent running about 8 searches/day fits SerpApi's free tier indefinitely. At 1,000–5,000/month, SerpApi ($25–$75) costs more than SearchAPI ($40 flat up to 10k) above about 1,600 searches/month.
- Google for Jobs aggregates postings from LinkedIn, Indeed, ZipRecruiter, Glassdoor and employer sites, so one Google Jobs query indirectly covers many boards without scraping them directly. This is lower legal risk than scraping LinkedIn or Indeed.

### Gaps
- The fetched Google Jobs page did not show whether SerpApi offers dedicated LinkedIn Jobs or Indeed engines in 2026.
- Not verified whether the "Google Jobs Listing" detail endpoint costs an extra search per job.

## JSearch (OpenWeb Ninja / RapidAPI)

### Takeaway
JSearch is a Google-for-Jobs-based aggregator that covers LinkedIn, Indeed, Glassdoor, ZipRecruiter and others. Third-party sources put the free plan at 200 requests/month and paid at $25/month for 10,000 requests. Neither figure was verified on the live vendor page.

### Cited Findings
- **Sources:** JSearch provides "real-time job postings and salary data from LinkedIn, Indeed, Glassdoor, and ZipRecruiter, plus other public job sites, via Google for Jobs." — [OpenWeb Ninja JSearch](https://www.openwebninja.com/api/jsearch)
- **Pricing (third-party, July 2026):** Free plan 200 requests/month, no credit card, 1,000 requests/hour. Pro $25/month for 10,000 requests, then $0.003 per request. Pay-as-you-go from $0.005/request. The source calls the free allowance "a demo." — [JobsPipe: Free job APIs in 2026 (Jul 25, 2026)](https://jobspipe.dev/blog/free-job-api)
- **Conflicting figure:** A separate JobsPipe FAQ describes the free allowance differently (1,000 jobs/month), which conflicts with the 200 requests figure. Note that JobsPipe is a competing vendor. — [JobsPipe FAQ](https://jobspipe.dev/answers/is-jsearch-api-free)
- **RapidAPI pricing page:** The page rendered no content, so the live plans could not be verified. — [RapidAPI JSearch pricing](https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch/pricing)

### Inferences
- If the $25 for 10k figure holds, JSearch is the cheapest option at 5,000 requests/month ($25), and its normalized schema is more convenient than raw Google Jobs SERP output.
- From general knowledge (not verified this session), JSearch returns fields such as `job_apply_link`, `apply_options[].is_direct`, `job_posted_at_datetime_utc`, `job_min_salary`/`job_max_salary` and `job_description`. The `is_direct` flag would help pick employer/ATS links. Verify this against the docs before relying on it.

### Gaps
- Official current pricing, rate limits and per-request result counts could not be confirmed. The OpenWeb Ninja page points to a manifest and the developer portal, and the RapidAPI page did not render.

## Other job-data APIs: Adzuna, USAJOBS, TheirStack, Jooble, Careerjet, The Muse, Remotive, RemoteOK, Himalayas, Arbeitnow, Findwork, Coresignal, Apify, Fantastic.jobs, JobsPipe, ATS board APIs

### Takeaway
Several sources are genuinely free: USAJOBS, Himalayas, RemoteOK, Arbeitnow, The Muse, Remotive's feed, and the public Greenhouse/Lever board APIs. Adzuna is free for evaluation. These mostly cover niches (federal, remote, EU, or a single employer).

For broad, direct-to-ATS coverage, the paid options are:
- Fantastic.jobs: from $45/month; 275k+ career sites, 60 ATS platforms, hourly refresh.
- TheirStack: 350 jobs/month free; $45/month for 5,000 jobs.
- Coresignal: from $49/month.

Apify actors are pay-per-result, about $0.25–$20 per 1,000 results.

### Cited Findings

**Free / near-free**
- **USAJOBS:** Free key via registration. Max 500 rows per page and 10,000 per query; no published request cap; data licensed to the registrant; resale and derivative works need written approval. — [JobsPipe (Jul 2026)](https://jobspipe.dev/blog/free-job-api); limits confirmed at [USAJOBS Rate Limiting](https://developer.usajobs.gov/guides/rate-limiting)
- **Adzuna:**
  - Every registered user gets a free key immediately with no payment details; the free tier "is intended for evaluating the API." — [Adzuna ToS (via search snippet)](https://developer.adzuna.com/docs/terms_of_service)
  - Commercial users get a 14-day trial, after which a license may be required. Attribution logo required; aggregate reuse needs written consent; limits are set per account. — [JobsPipe](https://jobspipe.dev/blog/free-job-api)
  - Exact rate limits were not confirmed. Third-party claims conflict (about 1,000 calls/month vs "hundreds per day"). — [JobsPipe Adzuna](https://jobspipe.dev/blog/adzuna-api)
- **Remotive:** Free public feed with no key; advised max 4 calls/day; delayed 24 hours; held 35 jobs when tested. Link-back and credit required; reposting to job boards prohibited. Private API "starting budget of $5k a month." — [JobsPipe](https://jobspipe.dev/blog/free-job-api)
- **RemoteOK:** Public JSON feed at `remoteok.com/api`, no key. The terms embedded in the feed require linking back and crediting Remote OK, or access is suspended. About 100 most recent jobs per tag; items appear 24 hours later than on the web. — [Apify RemoteOK actor listing summarizing feed terms](https://apify.com/retrainmap/remoteok-jobs); [RemoteOK legal](https://www.remoteok.com/legal)
- **Himalayas:** Free, public, no-auth JSON API. Endpoints `/jobs/api` (full feed) and `/jobs/api/search` (filtered); max 20 per request; OpenAPI 3.1 spec available. — [Himalayas Remote Jobs API docs](https://himalayas.app/docs/remote-jobs-api); [himalayas.app/api](https://himalayas.app/api)
- **Arbeitnow:** Free public API with no key; 100 jobs/page; refreshed hourly; skews to Germany/Europe; link-back requested. — [JobsPipe](https://jobspipe.dev/blog/free-job-api)
- **The Muse:** Free, key optional; hourly limits, higher with a key. Must link back; no cloning or scraping; copies must be deleted on termination. — [JobsPipe](https://jobspipe.dev/blog/free-job-api)
- **Jooble:** Key requires a form (name, company, website, phone); no published limits or pricing. — [JobsPipe](https://jobspipe.dev/blog/free-job-api)
- **Careerjet:** Key is issued per publisher website. Every call must include the end user's IP and user agent, which makes it designed for rendering results to visitors, not for building datasets. — [JobsPipe](https://jobspipe.dev/blog/free-job-api)
- **Greenhouse Job Board API:** Public per-company endpoint, no key, free, no published rate limit; you maintain company-to-board-token mappings. — [JobsPipe](https://jobspipe.dev/blog/free-job-api)
- **Lever Postings API:** Public per-company endpoint, no key, free; no published GET limit. — [JobsPipe](https://jobspipe.dev/blog/free-job-api)
- **JobsPipe** (the author of the above comparison, so a biased source): Free tier of 1,000 jobs to start; 2 requests/second; max 25 results/page; 30+ sources. — [JobsPipe](https://jobspipe.dev/blog/free-job-api)

**Paid / data vendors**
- **TheirStack:**
  - Free tier is 350 credits/month, at 1 credit per job returned via API.
  - Paid monthly: 1,500 credits $19; 5,000 $45; 10,000 $69; 20,000 $85; 50,000 $155; 100,000 $225.
  - Credits are charged only when data is returned, and repeated calls re-charge. Unused paid credits roll over up to 12 months.
  - Rate limit 4 requests/second; up to 500 results/page.
  - Source: [TheirStack pricing](https://theirstack.com/en/pricing)
- **Fantastic.jobs (active-jobs-db):**
  - Self-serve plans from $45/month with a 14-day free trial. 12M+ jobs/month from 275k+ career sites and 60 ATS platforms; hourly refresh. Also has a Backfill API (6 months), expired/modified-job endpoints and an hourly firehose. — [Fantastic.jobs "Best Job Posting APIs" (updated Nov 2026)](https://fantastic.jobs/article/best-job-posting-apis)
  - Also sold on RapidAPI and as Apify actors (e.g., Career Site Job Listing API, Advanced LinkedIn Job Search API). Its About page says RapidAPI "starts from $1 per 1,000 jobs." — [fantastic.jobs/about](https://fantastic.jobs/about); [Apify Career Site Job Listing API](https://apify.com/fantastic-jobs/career-site-job-listing-api)
  - A third-party review cites $9.00–$1.40 per 1,000 jobs and a trial of 500 jobs / 100 requests; this is not vendor-verified. — [SyncGTM review](https://syncgtm.com/blog/fantastic-jobs-review)
- **Coresignal:** Official docs give a free trial of 2,000 credits valid 7 days (once per company email domain); self-serve from $49/month; about 1 credit per job posting. Older pages cite 200 Collect / 400 Search credits, which conflicts. — [Coresignal free trial docs](https://docs.coresignal.com/self-service/account-management/free-trial); [Coresignal plans](https://docs.coresignal.com/self-service/account-management/plans-and-pricing); [Cybernews review 2026](https://cybernews.com/crm-and-sales-tools/coresignal-review/)
- **Apify:**
  - The platform gives $5/month of free credit, billed by compute/run. — [JobsPipe](https://jobspipe.dev/blog/free-job-api)
  - Community LinkedIn jobs actors range from about $0.25/1k results to $10–$20/1k. — e.g., [meka.im LinkedIn Jobs Scraper ($0.30/1k)](https://apify.com/meka.im/linkedin-jobs-scraper); [harshmaur LinkedIn Jobs ($0.5/1k)](https://apify.com/harshmaur/linkedin-jobs-scraper)
  - Indeed actors range from about $0.08 to $3/1k. — e.g., [valig Indeed Jobs Scraper](https://apify.com/valig/indeed-jobs-scraper/pricing); [cirkit Indeed Jobs Scraper](https://apify.com/cirkit/indeed-jobs-scraper/pricing)
  - Proxy and platform usage may be billed separately. Prices vary by actor and change often.
- **Enterprise-only (not practical for an individual):** Lightcast (demo required, no self-serve); LinkUp; Crustdata; Blat. — [Fantastic.jobs article](https://fantastic.jobs/article/best-job-posting-apis)

### Inferences
- **Direct employer/ATS apply links:**
  - Highest confidence: Greenhouse/Lever public board APIs (the posting is the employer's own ATS page), Fantastic.jobs (sourced from career sites/ATS), USAJOBS (`ApplyURI` on usajobs.gov), and TheirStack (aggregates from boards and ATS; mix not verified).
  - Aggregator links: Adzuna (`redirect_url` goes through Adzuna), Jooble, Careerjet, Remotive/RemoteOK/Himalayas (link to the board's page, which then links out), and Google Jobs-based APIs (`apply_options` mixes boards and sometimes the employer).
- **Recommended low-cost stack for one US job seeker:**
  - Discovery: SerpApi free (250/month) or SearchAPI $40, or JSearch's free/$25 tier, for Google Jobs coverage.
  - Remote: Himalayas + RemoteOK (free).
  - Federal: USAJOBS (free).
  - Target companies: direct Greenhouse/Lever/Ashby board polling (free).
  - Optional: TheirStack's 350 free jobs/month, or Fantastic.jobs at $45 for direct-ATS breadth.
- **Cost at 1,000–5,000 searches/month:**
  - SerpApi: $25 at 1k; $75 at 5k.
  - SearchAPI: $40 flat.
  - JSearch: $25 (unverified).
  - TheirStack bills per job, not per search: 5,000 jobs costs $45.
  - Fantastic.jobs: from $45.
  - Coresignal: from $49.
  - Apify: about $0.25–$3 per 1k jobs plus platform costs.

### Gaps
- **Findwork.dev:** No current pricing or terms found.
- **The Muse:** Exact hourly limits not confirmed.
- **Jooble and Careerjet:** No published limits found.
- **Adzuna:** Exact free-tier rate limits and US field details (salary, full vs truncated description) not confirmed from official docs; by general knowledge Adzuna descriptions are truncated snippets, which is unverified.
- **Fantastic.jobs:** Exact current self-serve tiers and RapidAPI plan quotas not confirmed on the live pricing page.
- **Ashby:** Public posting API not researched.
- **Freshness:** Per-source freshness is only partially known: Fantastic.jobs hourly, Arbeitnow hourly, RemoteOK and Remotive 24h delayed, Google Jobs real-time at query.

## LinkedIn and Indeed: official APIs, ToS on scraping, and third-party scraper risk

### Takeaway
Neither LinkedIn nor Indeed offers an official job-search API that an individual can use in 2026:
- **LinkedIn:** Its Job Posting API is partner-only (ATS / job distributors), for posting jobs, not searching them, and LinkedIn is "currently not accepting new partnerships."
- **Indeed:** The Publisher (job search) API is gone; remaining Indeed APIs are employer/ATS-side and partner-gated.

LinkedIn explicitly prohibits crawlers, bots and scraping extensions, and it actively litigates (Proxycurl was shut down in 2025). Using third-party LinkedIn/Indeed scrapers carries ToS-breach and account risk. Google Jobs-based APIs are the lower-risk indirect route.

### Cited Findings
- **LinkedIn Job Posting API:**
  - "We are currently not accepting new partnerships for LinkedIn's Job Posting API." It lets "authorized third parties such as clients, ATS systems, and job distributors to post jobs." Use "is restricted to those developers approved by LinkedIn" and requires a signed API agreement. The page was updated 2026-12-04.
  - The API is for posting jobs; no job-search endpoint for individuals is described.
  - Source: [LinkedIn Job Posting API Overview (Microsoft Learn)](https://learn.microsoft.com/en-us/linkedin/talent/job-postings/api/overview)
- **LinkedIn on automation:** LinkedIn does not permit third-party software, including "crawlers," bots, browser plug-ins or extensions, that scrape or automate activity on LinkedIn. — [LinkedIn Help: Prohibited software and extensions](https://www.linkedin.com/help/linkedin/answer/a1341387)
- **LinkedIn v. hiQ:** A 2022 court order affirmed LinkedIn's positions. Scraping public pages is not automatically a CFAA violation, but breach-of-contract claims for unauthorized scraping survive. — [LinkedIn newsroom, Nov 2022](https://news.linkedin.com/2022/november/court-order-affirms-linkedin-s-legal-positions-against-hiq-in-da)
- **Proxycurl:**
  - LinkedIn sued Proxycurl (LinkedIn Corp. v. Nubela Pte. Ltd., N.D. Cal. 3:25-cv-00828) in January 2025 over fake accounts and scraping millions of profiles.
  - Proxycurl shut down on July 4, 2025. A permanent injunction required deletion of the scraped data.
  - Mostly vendor-blog sources, and one gives conflicting 2026 dates. — [ZoomInfo Pipeline](https://pipeline.zoominfo.com/sales/proxycurl-api); [Unipile](https://www.unipile.com/proxycurl-alternative/)
- **Indeed Publisher API:**
  - "Was free, it was excellent, and it is gone." Old doc URLs redirect to Indeed's partner site; `api.indeed.com` has no DNS record.
  - Remaining Indeed APIs are employer/ATS-side and partner-approved, with no job-search endpoint and no self-serve route.
  - Source: [JobsPipe (Jul 2026)](https://jobspipe.dev/blog/free-job-api)

### Inferences
- **Risks of third-party scrapers of LinkedIn/Indeed** (SearchAPI LinkedIn/Indeed engines, Apify actors):
  - The data provider bears the direct scraping risk. The user still faces data-provenance and ToS issues if they log in or store the data.
  - Some actors are cookie-based and use the user's own LinkedIn session; those risk account restriction. Prefer "no cookies" actors.
  - The scraper service can break or shut down abruptly (as Proxycurl did).
- **Lower-risk alternatives:**
  - Google Jobs-based APIs, which surface LinkedIn/Indeed postings indirectly through Google's index.
  - Applying on the employer's own ATS page found via `apply_options` or `apply_links`.
- An agent that auto-applies through LinkedIn Easy Apply or Indeed Apply would directly violate the automation bans. Discovery via APIs plus applying on employer ATS pages avoids this.

### Gaps
- Indeed's current Terms of Service text on scraping/automation was not retrieved from a primary source.
- LinkedIn User Agreement section numbering (e.g., §8.2) was not verified from LinkedIn's official text.
- No primary-source legal analysis specific to personal, non-commercial use of scraped job listings was found.

## AWS Marketplace / AWS Data Exchange job-postings datasets

### Takeaway
AWS Marketplace / Data Exchange has job-postings products, mainly Techmap (per-country S3 datasets plus a pay-per-use API at $0.010 per request of 10 postings), Bright Data samples, and Revelio Labs via BattleFin. These are bulk/analytics feeds. Techmap's US feed and pay-per-use API are the only ones plausibly sized for a personal AWS-native build.

### Cited Findings
- **Techmap:** Per-country/regional job-posting datasets delivered via AWS Data Exchange as S3 files. The US listing adds about 60.9K new postings daily, with history from Jan 1, 2020. Also sells 3-month feeds and a pay-per-use API at "0.010 USD per successful request of 10 postings." — [AWS Marketplace search results (Techmap listings)](https://aws.amazon.com/marketplace/pp/prodview-3wgkqjxe5ieg4)
- **Bright Data:** Free 1,000-row sample dataset; full dataset requires contacting them. — [AWS Marketplace listings](https://aws.amazon.com/marketplace/pp/prodview-c4xjytslo7mqy)
- **Revelio Labs:** Listed by BattleFin; workforce data from profiles, resumes and postings; monthly, from 2008. — [AWS Marketplace listings](https://aws.amazon.com/marketplace/pp/prodview-bziefvdmb2dhs)

### Inferences
- At $0.01 per 10 postings, the Techmap pay-per-use API costs about $10 for 10,000 postings. That is competitive, and billing would go through the user's AWS account, which suits an AWS-native architecture.
- Full S3 dataset subscriptions are likely priced for enterprises.

### Gaps
- The search tool returned many listings with generic titles, so the mapping of each product ID to its vendor is uncertain. Exact listing names, prices and terms for Techmap's US dataset were not individually fetched.
- No AWS Marketplace listing for Coresignal, LinkUp or Fantastic.jobs was confirmed.
- Freshness of the Data Exchange file feeds (daily vs weekly drops) and their personal-use licensing terms were not verified.
