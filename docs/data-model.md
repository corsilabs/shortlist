# Data model

A starting point, not a migration. Types are PostgreSQL. The tables that exist are created by the numbered migrations in [`src/shortlist/migrations/sql/`](../src/shortlist/migrations/sql) (D36); so far `company_boards` and `postings`, without `embedding` (B11). JSON Schemas for the file formats are in [`schemas/`](../schemas).

## Files (S3)

| Object | Key pattern | Schema | Notes |
|---|---|---|---|
| Fact sheet | `fact-sheet/fact_sheet.yaml` (bucket versioning on) | `schemas/fact_sheet.schema.json` | Source of truth for every claim |
| Profile | `profile/profile.yaml` | see `data/profile.example.yaml` | Attestation answers, preferences, search queries |
| Posting snapshot | `postings/{posting_id}/{content_hash}.json` | — | Exactly what the models saw |
| Resume selection | inside the manifest | `schemas/resume_selection.schema.json` | The model's only resume output |
| Manifest | `manifests/{manifest_hash}.json` | `schemas/manifest.schema.json` | What the owner approves |
| Rendered files | `files/{manifest_hash}/resume.docx`, `resume.pdf`, `cover_letter.pdf` | — | Served only after the approval check |
| Raw email | `email/raw/{ses_message_id}` | — | Written by SES |

**Hashing.** `manifest_hash` = SHA-256 of the manifest's `content` object serialised as canonical JSON (keys sorted, UTF-8, no insignificant whitespace). Validation results and timestamps sit outside `content`, so re-validating does not change the hash.

## Tables (Aurora)

```sql
-- Companies and where their jobs are published
company_boards (
  id              uuid primary key,
  company         text not null,
  ats             text not null,            -- greenhouse | lever | ashby | smartrecruiters | workable
  board_token     text not null,
  etag            text,
  last_polled_at  timestamptz,
  last_status     int,
  poll_interval   interval not null default '6 hours',
  enabled         boolean not null default true,
  discovered_via  text,                     -- serpapi | manual | similar_company
  failures        int not null default 0,   -- polls in a row that failed; picks the back-off (D37)
  next_poll_after timestamptz,              -- back-off or Retry-After: not polled before (D37)
  unique (ats, board_token)
);

postings (
  id               uuid primary key,
  board_id         uuid references company_boards,   -- null for "manual source"
  external_id      text,                    -- the ATS job ID
  company          text not null,
  title            text not null,
  location         text,
  apply_url        text not null,
  content_hash     text not null,
  first_seen_at    timestamptz not null,
  last_seen_at     timestamptz not null,
  missed_fetches   int not null default 0,  -- 2 => closed
  closes_at        timestamptz,
  status           text not null,           -- open | closed | unsafe
  requirements     jsonb,                   -- extracted by the scorer, with knockout_questions
                                            -- and lowered_because (D35)
  questions        jsonb,                   -- application questions, where the ATS exposes them
  fit_score        int,
  fit_rationale    text,
  passed_at        timestamptz,             -- owner passed on it from the Jobs list (D27)
  pass_reason      text,                    -- wrong_level | location | pay | company
  embedding        vector(1024),
  dispatched_hash  text,                    -- content_hash last handed to scoring; differs => pending (D37)
  unique (board_id, external_id)
);

applications (
  id                  uuid primary key,
  posting_id          uuid not null references postings,
  started_by          text not null default 'owner',   -- owner | auto (auto is reserved, D27)
  execution_arn       text not null unique,
  status              text not null,        -- see states below
  closed_reason       text,
  current_manifest    text,                 -- manifest_hash
  validation_repairs  int not null default 0,   -- max 1
  review_revisions    int not null default 0,   -- max 1
  task_token          text,                 -- held server-side only
  created_at          timestamptz not null,
  updated_at          timestamptz not null
);

manifests (
  manifest_hash    text primary key,
  application_id   uuid not null references applications,
  revision         int not null,            -- 0 = first draft
  fact_sheet_version text not null,         -- S3 version ID
  s3_key           text not null,
  validation       jsonb not null,          -- hard-check results and warnings
  created_at       timestamptz not null
);

review_decisions (
  id                 uuid primary key,
  application_id     uuid not null references applications,
  execution_arn      text not null,
  manifest_hash      text not null references manifests,
  revision           int not null,
  decision           text not null,         -- approve | deny_job | deny_draft
  reason_code        text,
  note               text,
  flagged_claim_ids  text[],
  seconds_on_card    int,
  decided_at         timestamptz not null,
  unique (manifest_hash)                    -- one decision per manifest: idempotent clicks
);

submissions (
  application_id     uuid primary key references applications,
  manifest_hash      text not null references manifests,
  file_chosen        text,                  -- docx | pdf
  submitted_at       timestamptz not null,
  confirmed_by       text not null,         -- click | email
  seconds_to_submit  int
);

email_events (
  id                 uuid primary key,
  ses_message_id     text not null unique,
  received_at        timestamptz not null,
  screened           boolean not null,
  class              text not null,         -- application_received | rejection | interview_request
                                            -- | scheduling_confirmation | assessment | other
  application_id     uuid references applications,   -- null when unmatched
  match_confidence   real,
  extracted          jsonb,                 -- date, time, zone, people, link
  calendar_event_id  text
);

-- Screening and scoring spend per calendar month (UTC), checked before each posting (D39)
monthly_spend (
  month       date primary key,             -- the first day of the month, UTC
  micros      bigint not null default 0,    -- US dollars x 1,000,000
  updated_at  timestamptz not null
);
```

## The Jobs list

A posting has no application until the owner picks it (D27). The Jobs list is a query, not a status:

```sql
select p.* from postings p
where p.status = 'open'
  and p.passed_at is null
  and p.fit_score >= :threshold          -- drop this line for the "below threshold" filter
  and not exists (select 1 from applications a where a.posting_id = p.id)
order by p.fit_score desc, p.closes_at;
```

Pick inserts the `applications` row with status `to_be_drafted` and starts its execution. Pass sets `passed_at` and `pass_reason`. A posting added by hand has `board_id` null and is screened and scored like any other.

## Application states

```
(owner picks) → to_be_drafted → drafting → validating ─┬→ to_be_approved ─┬→ ready_to_submit → submitted → interviewing
                                        │                  ├→ (deny draft, first) → drafting
                                        └→ needs_you       └→ closed
```

| Status | Meaning | Leaves when |
|---|---|---|
| `to_be_approved` | Card in the approval queue | Decision, expiry, or posting closed |
| `needs_you` | Validation failed after its one repair, a render mismatch, a re-consent, or an interview proposal | Owner resolves or abandons |
| `ready_to_submit` | Approved; files unlocked | "I submitted" click, matched confirmation email, or posting closed |
| `submitted` | Owner has applied | Email event |
| `interviewing` | An interview email was matched | Email event or manual close |
| `closed` | Terminal. `closed_reason`: `denied`, `expired`, `unsafe`, `posting_closed`, `rejected_by_employer` | — |

## Reason codes

- **Pass on a posting, or deny job:** `wrong_level`, `location`, `pay`, `company`
- **Deny draft:** `inaccurate_claim`\*, `overstated`, `missing_experience`, `not_my_voice`, `wrong_answer`, `other`\* (\* note required)
