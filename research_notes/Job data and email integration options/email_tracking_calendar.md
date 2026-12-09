# Email tracking and calendar integration for a personal job-application tracker on AWS (as of Dec 2026)

## Option A: Gmail API with OAuth — scope classes, Testing/unverified/personal limits, CASA, label narrowing

### Takeaway
Every Gmail scope that can read mail, even `gmail.metadata` (headers only), is **restricted**. Only `gmail.labels` and two add-on scopes are non-sensitive. Restricted scopes normally need verification plus an annual security assessment (CASA) if the data is stored or sent through servers. A single-user personal app can avoid both: Google now documents a **"Personal mode"** limited to the creator's own account with no unverified-app screen, plus "fewer than 100 users" and "development/testing" exemptions. The catch is that apps left in **Testing** status get refresh tokens that **expire after 7 days**. No Gmail OAuth scope limits access to a single label.

### Cited Findings
- **Gmail scope classification (official table):**
  - Non-sensitive: `https://www.googleapis.com/auth/gmail.labels` ("View and edit labels"), `gmail.addons.current.action.compose`, `gmail.addons.current.message.action` — [Google: Gmail API scopes](https://developers.google.com/workspace/gmail/api/auth/scopes)
  - Sensitive: `gmail.addons.current.message.metadata`, `gmail.addons.current.message.readonly`, `gmail.send` — [Google: Gmail API scopes](https://developers.google.com/workspace/gmail/api/auth/scopes)
  - Restricted: `https://mail.google.com/`, `gmail.readonly` ("View messages and settings"), `gmail.compose`, `gmail.insert`, `gmail.modify` (read/compose/send, no permanent delete), `gmail.metadata` ("labels and headers, but not message bodies"), `gmail.settings.basic` (settings and filters), `gmail.settings.sharing` — [Google: Gmail API scopes](https://developers.google.com/workspace/gmail/api/auth/scopes)
- "If your app stores or transmits restricted-scope data on servers, you must pass a security assessment." Restricted scopes require restricted-scope verification and compliance with the API Services User Data Policy — [Google: Gmail API scopes](https://developers.google.com/workspace/gmail/api/auth/scopes)
- Restricted-scope apps need "secure data handling by submitting to an annual security assessment" by "a Google empanelled group of security assessors". Verification also requires brand verification (homepage, privacy policy, domain ownership) and a demo video of the OAuth flow. "You must only request the narrowest scope(s) your app needs" — [Google Cloud Help: Sensitive and restricted scopes requirements](https://support.google.com/cloud/answer/13464321)
- **Exemptions where verification is not needed (current Google Help page):**
  - **Personal mode:** "Personal mode apps are restricted exclusively to the creator's Google Account." These apps do **not** show the unverified-app warning.
  - **Limited audience:** fewer than 100 users. Users can click through the unverified-app warning, and growing past 100 users requires verification.
  - **Development/testing/staging:** not subject to verification, but the warning screen and 100-user cap apply.
  - **Internal:** Workspace/Cloud Identity org-owned project with the consent screen set to internal. No warning and no cap, but org users only.
  - All apps must still comply with the User Data Policy.
  — [Google Cloud Help: When is verification not needed](https://support.google.com/cloud/answer/13464323)
- Unverified apps get "100 new users in total, after the app presents the unverified app screen." Personal-mode apps are "restricted exclusively to your Google Account" and do not display the unverified-app screen — [Google Cloud Help: Unverified apps](https://support.google.com/cloud/answer/7454865)
- **Refresh tokens:**
  - A project in Testing status "is issued a refresh token expiring in 7 days", unless only name/email/profile scopes are requested.
  - Limit of "100 refresh tokens per Google Account per OAuth 2.0 client ID". The oldest token is silently invalidated.
  - Tokens also stop working when the user revokes access, the token goes unused for 6 months, or "the user changed passwords and the token has Gmail scopes."
  — [Google: Using OAuth 2.0 (refresh token expiration)](https://developers.google.com/identity/protocols/oauth2)
- **CASA cost (secondary sources, approximate):**
  - TAC Security Tier 2 is about $540 (Tier 3 $4,500), with a 1–3 week turnaround — [switchlabs.dev comparison](https://switchlabs.dev/post/casa-tier-2-tier-3-security-review-providers-pricing-and-the-cheapest-option)
  - One developer reported paying about $550, and another chose a $720 revalidation plan — [DEV Community](https://dev.to/rem4ik4ever/my-saas-passed-casa-tier-2-assessment-and-yours-can-to-here-is-how-1b20)
  - Google's official assessment page — [Google Cloud Help: Security Assessment](https://support.google.com/cloud/answer/13465431)
  - A 2026 guide says tier naming changed (e.g., "Assurance Level 2") — [deepstrike.io](https://deepstrike.io/blog/google-casa-security-assessment-2025)
- **Label narrowing:** the scope table has no label-scoped read permission. `gmail.labels` only manages labels and does not read messages — [Google: Gmail API scopes](https://developers.google.com/workspace/gmail/api/auth/scopes). The `watch` call can filter *notifications* by `labelIds` with `labelFilterBehavior: INCLUDE` — [Google: Gmail push notifications](https://developers.google.com/workspace/gmail/api/guides/push)

### Inferences
- For a single-user personal tracker, the cleanest path is a Google Cloud project in **Personal mode** (if available in the console for the user's account type) or "In production but unverified" with one user, requesting `gmail.readonly`. Production-unverified avoids the 7-day Testing refresh-token expiry. The user clicks through the unverified warning once. No CASA is needed because the app is exempt from verification.
- Staying in **Testing** mode is workable only if the user accepts re-consenting weekly. This is a reliability problem for an auto-updating dashboard.
- `gmail.metadata` gives no privacy advantage in classification terms (it is still restricted), and it lacks bodies, which classification needs. `gmail.readonly` is the narrowest scope that works. Use `gmail.modify` only if the app should apply labels or mark mail as read.
- A Gmail password change invalidates Gmail-scoped refresh tokens. The tracker needs a "reconnect Google" flow and an alarm on `invalid_grant`.
- Least-privilege at the *data* level must be enforced in code: always query `q=label:JobApps` or filter history by label. Google cannot enforce it at the scope level.

### Gaps
- I could not confirm from a primary source how "Personal mode" is enabled in the Google Auth Platform console, or whether it applies to consumer @gmail.com accounts and to restricted scopes. It appears only on the "verification not needed" page.
- I found no official statement of the Testing-mode test-user limit (commonly cited as 100). The pages I fetched mention only the 100-new-user cap.
- I found no official 2026 CASA price list. The prices above come from 2024–2026 secondary sources.

## Gmail push notifications (watch + Pub/Sub + history) and bridging to AWS; polling alternative

### Takeaway
`users.watch` publishes `{emailAddress, historyId}` to a Google Cloud Pub/Sub topic. The watch must be renewed at least every 7 days (Google recommends daily). The app then calls `history.list` from the last stored historyId. A Pub/Sub **push** subscription can POST directly to an AWS Lambda Function URL or API Gateway endpoint with a Google-signed JWT. Google warns that notifications can be delayed or dropped, so periodic `history.list` polling is a required fallback.

### Cited Findings
- **Watch setup:**
  - The watch request includes `topicName`, `labelIds` (e.g., `["INBOX"]`), and `labelFilterBehavior: "INCLUDE"`. A successful call "immediately sends a notification".
  - "You must call the watch method at least once every 7 days." Google recommends calling `watch` once per day.
  - The topic must grant publish to `gmail-api-push@system.gserviceaccount.com`. Domain-restricted sharing org policies may block this grant.
  — [Google: Gmail push notifications](https://developers.google.com/workspace/gmail/api/guides/push)
- **Notification handling:**
  - "Each Gmail user being watched has a maximum notification rate of one event per second", and excess notifications are dropped.
  - The payload is a PubsubMessage whose `message.data` is base64url JSON containing the email address and new historyId.
  - The app calls `history.list` with the last known historyId and stores the new one.
  - "In rare situations, notifications might be delayed or dropped." Google advises falling back to periodic `history.list` calls.
  — [Google: Gmail push notifications](https://developers.google.com/workspace/gmail/api/guides/push)
- **Pub/Sub push endpoint behavior:**
  - The endpoint must be a publicly addressable HTTPS POST endpoint.
  - With authentication enabled, "the Pub/Sub service signs a JWT and sends the JWT in the authorization header".
  - Status codes 102/200/201/202/204 acknowledge the message. Anything else causes redelivery with exponential backoff from 100 ms to 60 s.
  - Optional payload unwrapping sends raw data as the body.
  — [Google Cloud: Pub/Sub push subscriptions](https://docs.cloud.google.com/pubsub/docs/push)

### Inferences
- **AWS bridge design:**
  - Pub/Sub push subscription with OIDC auth goes to a Lambda Function URL (auth type NONE), and the Lambda verifies the Google JWT (issuer, audience, service-account email).
  - The Lambda enqueues to SQS and returns 204 quickly. A worker then calls `history.list`, filtered by label, and fetches messages.
  - An EventBridge Scheduler job renews `watch` daily and runs a safety-net `history.list` sweep, for example every 1–6 hours.
- The Google side still needs a GCP project with a Pub/Sub topic and subscription. For one user, Pub/Sub volume should fall within Pub/Sub's free tier, but I did not verify Pub/Sub pricing (see Gaps).
- **Polling only**, an EventBridge schedule that calls `history.list` or `messages.list?q=label:JobApps newer_than:1d` every 5–15 minutes, is simpler. It removes the GCP Pub/Sub dependency and is likely sufficient for a job tracker, where minutes of latency do not matter.
- If `history.list` returns 404 (historyId too old), the app should fall back to a full `messages.list` resync.

### Gaps
- I did not fetch Gmail API usage quotas (per-project daily quota units, per-user rate limits, per-method unit costs) or Pub/Sub pricing. Check https://developers.google.com/workspace/gmail/api/reference/quota.
- I did not confirm the historyId retention window (how long before `history.list` returns 404).

## Option B: Gmail filter forwarding to Amazon SES email receiving (receipt rules → S3/Lambda/SNS)

### Takeaway
This option is fully AWS-native and needs no Google OAuth scopes. A Gmail filter forwards matching mail to an address on a domain you own whose MX points to SES inbound. SES stores the raw MIME in S3 (up to 40 MB) and triggers Lambda. Cost is negligible ($0.10 per 1,000 emails plus $0.09 per 1,000 256 KB chunks). The trade-offs:
- You need a custom domain with MX records.
- You must complete Gmail's forwarding-address verification link, which arrives via SES.
- Spam is never forwarded, and filters only see future mail (no backfill).
- Threading and context are lost.

### Cited Findings
- **Supported regions:** SES email receiving is supported in us-east-1, us-east-2, us-west-1, us-west-2, af-south-1, ap-southeast-3, ap-south-1, ap-northeast-3, ap-northeast-2, ap-southeast-1, ap-southeast-2, ap-northeast-1, ca-central-1, eu-central-1, eu-west-1, eu-west-2, eu-south-1, eu-west-3, eu-north-1, il-central-1, me-south-1, and sa-east-1. The MX target is `inbound-smtp.<region>.amazonaws.com`. Receiving is not supported in GovCloud — [AWS General Reference: SES endpoints and quotas](https://docs.aws.amazon.com/general/latest/gr/ses.html)
- All receiving resources except S3 (SNS topics, KMS keys, Lambda) must be in the same Region as the SES endpoint, with one active receipt rule set — [AWS SES DG: Regions](https://docs.aws.amazon.com/ses/latest/dg/regions.html)
- **Receipt rules and identities:** rules apply to verified identities (domains, subdomains, or addresses on verified domains). Recipient conditions match SMTP envelope `RCPT TO`, not the To:/Cc: headers — [AWS SES DG: Email receiving concepts](https://docs.aws.amazon.com/ses/latest/dg/receiving-email-concepts.html)
- **Receipt rule actions:** add header, bounce, invoke Lambda, deliver to S3, publish to SNS (full email content), stop rule set, WorkMail — [AWS SES DG: Email receiving concepts](https://docs.aws.amazon.com/ses/latest/dg/receiving-email-concepts.html)
- **Size limits:** "If you store emails in an S3 bucket, the maximum email size (including headers) is 40 MB. If you receive your emails through Amazon SNS notifications, the maximum email size (including headers) is 150 KB." The recommended pattern is S3 action, then Lambda (async) — [AWS SES DG: Email receiving concepts](https://docs.aws.amazon.com/ses/latest/dg/receiving-email-concepts.html)
- **Authentication and scanning:** SES checks SPF/DKIM/DMARC and optionally scans for spam and viruses (enabled by default). Results appear in the SNS notification and as `Authentication-Results`, `X-SES-Spam-Verdict`, and `X-SES-Virus-Verdict` headers in S3. SES takes no action on the verdicts itself — [AWS SES DG: Email receiving concepts](https://docs.aws.amazon.com/ses/latest/dg/receiving-email-concepts.html)
- **Pricing:** inbound email costs $0.10 per 1,000 emails, plus $0.09 per 1,000 incoming mail chunks (1 chunk = 256 KB). There is no inbound-specific free tier, only general AWS Free Tier credits (up to $200 for new accounts). Mail Manager (not needed here) costs $0.15 per 1,000 emails, plus $50/month per open ingress endpoint — [AWS SES pricing](https://aws.amazon.com/ses/pricing/)
- **Gmail forwarding:**
  - "A verification message is sent to the forwarding email address." You confirm via the link, and then "you can forward messages to that email address."
  - To forward only some mail, create a filter and choose "Forward it". "We forward all new messages to the account, except for spam."
  - A forwarding reminder notice appears for the first week.
  — [Gmail Help: Automatically forward Gmail messages](https://support.google.com/mail/answer/10957)

### Inferences
- **Setup sequence:**
  1. Own a domain (e.g., Route 53).
  2. Verify it in SES in a receiving region.
  3. Add an MX record pointing to `inbound-smtp.<region>.amazonaws.com`.
  4. Create a receipt rule for, e.g., `jobs@track.example.com`, with an S3 action followed by a Lambda action.
  5. Add the address in Gmail. The verification email lands in S3, and the user opens the raw MIME and clicks the confirmation link.
  6. Create Gmail filters (from:(greenhouse.io OR lever.co OR myworkday.com …) or subject keywords) with "Forward it".
- **Pros vs Gmail API:**
  - Zero Google OAuth exposure. The tracker never holds a credential that can read the whole mailbox, which is true least privilege, because the user decides what is forwarded.
  - No 7-day token or Testing-mode issues, no GCP project, no watch renewal.
  - Natively event-driven on AWS, with near-zero cost at personal volume (likely under $0.01/month).
- **Cons:**
  - Filter misses: recruiter mail from personal or company domains won't match ATS-domain filters, and spam-foldered mail is not forwarded.
  - No backfill of historical mail.
  - The forwarded copy loses Gmail labels, thread IDs, and Gmail-side state.
  - SPF/DKIM results reflect Gmail's forwarding (Gmail typically re-sends with SRS, so DKIM of the original sender may still pass).
  - Requires a domain and DNS.
  - Forwarded mail sits in S3, so encryption and lifecycle rules are needed.
- **Hybrid option:** forward a broad filter (job keywords) to SES, and occasionally have the user forward misses manually to the same address.

### Gaps
- I did not verify whether Gmail limits the number of forwarding filters or forwarded messages per day for consumer accounts.
- I did not verify the exact SNS/Lambda event payload fields for SES inbound (e.g., `receipt.spfVerdict`). The concepts page only references them.

## Option C: IMAP with app passwords; Workspace vs consumer Gmail

### Takeaway
Google ended "less secure apps" (plain username and password) access in 2025. App passwords remain the documented exception (they require 2-Step Verification). IMAP with an app password is therefore still technically possible for a personal account. However, an app password grants full mailbox access with no scope limits. It is the least-privilege-worst option, and Workspace admins can disable IMAP.

### Cited Findings
- Google's transition guidance says access to less secure apps was turned off for Google Accounts as of March 14, 2025. Third-party apps must use OAuth for Gmail, Calendar, and Contacts, "with the exception of app passwords" — [Google Workspace: Transition from less secure apps to OAuth](https://knowledge.workspace.google.com/admin/sync/transition-from-less-secure-apps-to-oauth?hl=en)
- The Workspace admin page says Google Workspace accounts no longer support less secure apps starting May 1, 2025. For some devices, an app password can be used instead of OAuth — [Google Workspace Admin Help: Control access to less secure apps](https://support.google.com/a/answer/6260879?hl=en)
- A University of Michigan IT note reports date inconsistencies, with the LSA setting still visible in their tenant as of September 2025 — [U-M TeamDynamix KB](https://teamdynamix.umich.edu/TDClient/30/Portal/KB/PrintArticle?ID=12070)
- Workspace admins can turn POP/IMAP on or off for users — [Google Workspace Admin Help: Turn POP & IMAP on or off](https://support.google.com/a/answer/105694?hl=en-EN)
- Changing the Google password also revokes Gmail-scoped OAuth refresh tokens — [Google: Using OAuth 2.0](https://developers.google.com/identity/protocols/oauth2)

### Inferences
- IMAP plus an app password stored in AWS Secrets Manager, polled by a scheduled Lambda, is the quickest hack. It needs no GCP project and no verification. However, it is a full-mailbox credential, it carries the risk that Google may restrict app passwords further, and IMAP via OAuth (XOAUTH2) would need the restricted `https://mail.google.com/` scope anyway.
- For Workspace accounts, an **Internal** OAuth app is the better route: no verification and no 100-user cap, but the user must be the Workspace admin or have one.

### Gaps
- I did not find a primary 2026 source confirming that consumer Gmail still offers app passwords, or any announced deprecation date. Google's "Sign in with app passwords" help page was not fetched.

## Classifying ATS emails (sender domains, matching, open-source projects, accuracy, prompt injection)

### Takeaway
Several open-source and hobby projects already do Gmail-plus-LLM job tracking: JappTracker, Apply Potato, ApplyTrail, CareerSync, a Gmail-plus-Claude-Haiku tracker, and n8n workflows. They share a pattern:
- Pre-filter by ATS sender domains and subject keywords.
- Have an LLM extract company, role, and status with a strict schema.
- Guard against misclassification (rejections phrased politely) using forward-only status transitions and human approval.

Inbound email is untrusted input, so the LLM must have no tools beyond emitting structured output.

### Cited Findings
- **JappTracker** (ThamerD): uses ChatGPT to identify job-related emails, tracks Applied/Interview/Rejected in Notion, and checks for duplicates — [GitHub: ThamerD/JappTracker](https://github.com/ThamerD/JappTracker)
- **Apply Potato**: self-hosted, monitors status via Gmail using GPT-4o-mini or Gemini, and syncs to Google Sheets — [GitHub: coolbrother/apply-potato](https://github.com/coolbrother/apply-potato)
- **ApplyTrail**: searches for mail from known hiring platforms (Greenhouse, Lever, Workday) plus subjects containing "application", "interview", or "offer", then classifies status — [GitHub: rutuu/ApplyTrail](https://github.com/rutuu/ApplyTrail)
- A Gmail-plus-Claude tracker uses a tool-call schema to extract only real job emails (not newsletters) with Claude Haiku — [DEV Community write-up](https://dev.to/bangadpurva/build-an-ai-job-tracker-with-gmail-claude-published-auto-extracts-applications-statuses-and-1hnl)
- Another Gmail-to-job-tracker system write-up — [DEV Community: maninampally](https://dev.to/maninampally/how-i-built-an-ai-system-that-turns-gmail-into-a-job-tracker-2an5)
- An n8n workflow uses GPT-4o-mini with an **approval step** before updating rows — [n8n workflow 15463](https://n8n.io/workflows/15463-track-daily-job-applications-from-gmail-to-google-sheets-via-gpt-4o-mini-with-approval/). An Ollama-based local workflow for status categorization also exists — [n8n workflow 15299](https://n8n.io/workflows/15299-automatic-workflow-to-categorise-your-job-status/)
- A Codeberg design discussion proposes that emails may only move an application forward or sideways in status, so a late confirmation doesn't overwrite an interview status — [Codeberg: Job Tracking System #1](https://codeberg.org/Sylos-Creator/Project-Ideas/issues/1)
- **Sender patterns:**
  - Greenhouse states that verified emails from customers' Greenhouse accounts come only from `no-reply@greenhouse.io` — [Greenhouse: candidate phishing scams](https://www.greenhouse.com/candidate-phishing-scams)
  - Workable sends no-reply automated candidate emails from a candidates subdomain — [Workable Help](https://help.workable.com/hc/en-us/articles/1500008434401)
  - Gem and Jobvite let customers send from their own company domain, so the sender domain can be the employer's, not the ATS's — [Gem Help](https://help.gem.com/internal/application-review-branded-no-reply); [Jobvite Help](https://help.jobvite.com/hc/en-us/articles/8987308341917)
- **Phishing risk:** recruiting phishing campaigns impersonate hiring teams — [Greenhouse: candidate phishing scams](https://www.greenhouse.com/candidate-phishing-scams). The SES inbound path provides SPF/DKIM/DMARC verdicts that can be used as a trust signal — [AWS SES DG](https://docs.aws.amazon.com/ses/latest/dg/receiving-email-concepts.html)

### Inferences
- **Classification pipeline:**
  1. **Deterministic pre-filter:** sender domain allowlist (greenhouse.io, lever.co, myworkday.com/workday, ashbyhq.com, icims.com, linkedin.com, smartrecruiters, workable, jobvite) plus keyword rules.
  2. **LLM extraction** (e.g., Claude Haiku on Amazon Bedrock) into a JSON schema: `{is_job_related, company, role_title, req_id, ats, event_type ∈ [application_received, rejection, assessment, interview_request, interview_scheduled, offer, other], interview_datetime, timezone, confidence}`.
  3. **Matching** to an existing application using normalized company name, req/job ID (Workday and iCIMS often include req numbers), role title fuzzy match, and Gmail threadId (Option A only).
  4. **State machine** with forward-only transitions (rejection and offer are terminal), plus a low-confidence queue for human review.
- **Accuracy concerns:**
  - Polite rejections ("we've decided to move forward with other candidates") get misread as positive, so read bodies, not only subjects.
  - Company names hide behind ATS domains, so extract from body or signature.
  - Duplicates arise from multiple confirmation emails.
  - LinkedIn "Easy Apply" confirmations versus job-alert noise.
- **Prompt injection:** treat all email text as data. The classifier LLM gets no tools (no calendar write, no email send). Calendar events are created only by deterministic code from validated fields, with confirmation in the dashboard. Strip or limit links, never follow URLs from email, and cap body length.

### Gaps
- I could not verify the exact sender domains for Lever, Workday, Ashby, iCIMS, or LinkedIn from primary docs. A web search for the Greenhouse subdomain `greenhouse-mail.io` (often seen in real headers) returned nothing authoritative, so treat any sender-domain list as one to validate against the user's own mailbox headers.
- I found no peer-reviewed paper or benchmark on job-email classification accuracy. Accuracy evidence is anecdotal (blog write-ups).

## Google Calendar API scopes, secondary calendar, verification; AgentCore Identity for Google 3LO

### Takeaway
`https://www.googleapis.com/auth/calendar.app.created` ("Create secondary calendars and manage events on them") is the least-privilege fit. The tracker creates its own "Job Interviews" secondary calendar and writes only there. Alternatives:
- `calendar.events.owned`: events on calendars you own.
- `calendar.events`: all calendars.

Amazon Bedrock AgentCore Identity supports Google as an outbound OAuth2 credential provider (`GoogleOauth2`) with a token vault and automatic refresh-token use. It does not change Google's verification or Testing-mode rules.

### Cited Findings
- **Calendar scopes (official list):**
  - `calendar` (full)
  - `calendar.events` (read/modify events on all calendars)
  - `calendar.events.owned` (read/create/change/delete events on calendars you own)
  - `calendar.app.created` ("Create secondary calendars and manage events on them")
  - `calendar.calendars` (view/change properties and create secondary calendars)
  - `calendar.calendarlist`, `calendar.freebusy`, and others
  - The page does not label sensitivity.
  — [Google: Calendar API auth scopes](https://developers.google.com/workspace/calendar/api/auth)
- Google gives reading calendar events as an example of a sensitive scope. Sensitive-scope verification typically takes 3–5 business days — [Google: Sensitive scope verification](https://developers.google.com/identity/protocols/oauth2/production-readiness/sensitive-scope-verification)
- **AgentCore Identity setup for Google:**
  - `credentialProviderVendor: "GoogleOauth2"` with clientId and clientSecret.
  - AgentCore issues a **unique per-provider callback URL** (e.g., `https://bedrock-agentcore.us-east-1.amazonaws.com/identities/oauth2/callback/<uuid>`), which must be registered as a redirect URI in Google.
  - Authorized domains must include `bedrock-agentcore.<region>.amazonaws.com`.
  — [AWS: AgentCore Identity – Google](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/identity-idp-google.html)
- AgentCore "automatically stores and uses refresh tokens when available from OAuth2 providers". When an access token expires it uses the stored refresh token, but the provider must be configured to issue refresh tokens — [AWS: AgentCore obtain OAuth 2.0 access token](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/identity-authentication.html)
- The 3LO flow uses `@requires_access_token(..., auth_flow="USER_FEDERATION")`. The user completes browser consent (session binding) before the token is returned — [AWS: AgentCore Identity getting started with Google](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/identity-getting-started-google.html); community walkthrough (Jan 2026, Google Drive 3LO) — [Classmethod](https://dev.classmethod.jp/en/articles/amazon-bedrock-agentcore-identity-3lo-google-drive/); samples — [awslabs/amazon-bedrock-agentcore-samples](https://github.com/awslabs/amazon-bedrock-agentcore-samples/tree/main/01-tutorials/03-AgentCore-identity/05-Outbound_Auth_3lo)

### Inferences
- **Recommended Calendar scope:** `calendar.app.created`. It cannot touch the user's primary calendar. Interviews appear on a dedicated, toggleable calendar, and deleting the calendar cleans up. Use `calendar.events.owned` only if events must land on the primary calendar.
- One Google OAuth client can request both `gmail.readonly` and `calendar.app.created`. Under Personal or unverified mode, the combined consent is fine for one user.
- **AgentCore Identity vs plain AWS:**
  - AgentCore Identity's token vault removes the need to hand-roll refresh-token storage (otherwise Secrets Manager or DynamoDB plus KMS) and the callback endpoint.
  - It fits if the tracker is an AgentCore-hosted agent. For a plain Lambda pipeline, storing the refresh token in Secrets Manager is simpler.
  - Either way, the 7-day Testing expiry and Gmail-password-change revocation still apply, because those are Google-side rules.
- Calendar events should be created by deterministic code from validated extraction fields, not by the LLM directly, to limit prompt-injection impact.

### Gaps
- No official source fetched gives the sensitivity classification of `calendar.app.created` or `calendar.events.owned`. Check the scope picker in the Google Auth Platform console, where each scope is labeled.
- I did not confirm whether AgentCore Identity automatically sends Google's `access_type=offline` and `prompt=consent` (needed to get a refresh token), or how to pass custom parameters.

## 2025–2026 Google policy changes relevant to this design

### Takeaway
The relevant changes are:
- Less-secure-app (password) access was turned off in 2025: from March 14, 2025 for Google Accounts and from May 1, 2025 for Workspace. App passwords are the remaining exception.
- Google's verification guidance now lists a "Personal mode" for creator-only apps, with no unverified-app screen.
- Restricted scopes still require an annual third-party security assessment, now with renamed assurance levels.

### Cited Findings
- LSA turned off and OAuth required, except for app passwords — [Google Workspace: Transition from less secure apps to OAuth](https://knowledge.workspace.google.com/admin/sync/transition-from-less-secure-apps-to-oauth?hl=en); Workspace from May 1, 2025 — [Google Workspace Admin Help](https://support.google.com/a/answer/6260879?hl=en)
- Personal mode exemption ("restricted exclusively to the creator's Google Account") — [Google Cloud Help: When is verification not needed](https://support.google.com/cloud/answer/13464323)
- Annual security assessment for restricted scopes — [Google Cloud Help: Restricted scope requirements](https://support.google.com/cloud/answer/13464321); naming change to "Assurance Level" tiers (secondary) — [deepstrike.io](https://deepstrike.io/blog/google-casa-security-assessment-2025)

### Inferences
- "Personal mode" seems purpose-built for this exact use case, a developer reading their own Gmail. If it covers restricted Gmail scopes on consumer accounts, it is the best Option A configuration.

### Gaps
- No primary source found on the launch date or full details of Personal mode, or on any 2026 changes to refresh-token lifetimes for unverified or production apps.
