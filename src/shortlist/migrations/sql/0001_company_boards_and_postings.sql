-- Companies whose public job boards are polled, and the postings found on them.
-- The columns follow docs/data-model.md, including the daily run's (D37). Applied once by
-- the schema custom resource (D36); never edit this file after it has been deployed: add a
-- new numbered migration instead.

create table company_boards (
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

-- No embedding column yet. The model and its dimension are still open (B11), and pgvector
-- is not enabled on the cluster. When retrieval is built, a later migration runs
-- `create extension if not exists vector` and adds `embedding vector(<dimension>)`.
create table postings (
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
  dispatched_hash  text,                    -- content_hash last handed to scoring; differs => pending (D37)
  unique (board_id, external_id)
);
