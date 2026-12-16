-- The running total of screening and scoring spend per calendar month (UTC), which the
-- scoring Lambda checks before each posting (D39). In micro-dollars, so sums are exact.
-- Applied once by the schema custom resource (D36); never edit this file after it has
-- been deployed: add a new numbered migration instead.

create table monthly_spend (
  month       date primary key,             -- the first day of the month, UTC
  micros      bigint not null default 0,    -- US dollars x 1,000,000
  updated_at  timestamptz not null
);
