# evals

**Status:** the scoring eval set is built (M2); the drafting evals are M6. Fixtures for the hard checks started in M1.

- `fixtures/` - one failing case per hard check, plus every real denied draft with its reason and the revision that followed.
- `scoring/` - the fit-scoring eval set, below.
- Code evaluators: the hard checks; attestation answers match the profile; manifest complete.
- Trajectory evaluators: screen before draft, validate before manifest, approval before files unlock.
- LLM judges: relevance to the posting; voice match against the owner's samples.
- Report pass^k, not single-run pass rates. The suite gates every prompt, model or policy change.

## The scoring eval set

Fictional postings, each with the result a correct scorer gives it, scored against a
fictional person: `scoring/profile.yaml` and `data/fact_sheet.example.yaml`. Nothing here
comes from `data/private/`.

| File | What it holds |
|---|---|
| `scoring/suite.yaml` | The profile and fact sheet, the month years are counted to, and the years code must count |
| `scoring/profile.yaml` | A must-have, two deal breakers, a pay floor and an excluded company, so every rule code applies to a score has a case |
| `scoring/cases/*.yaml` | One posting each, named for its `id` |

A case has two parts:

- **`expect`**: what every live run must show. The allowed outcomes (`scored`, `unsafe`,
  `excluded`), an inclusive range for the final score, the profile entries the reply must
  copy into `deal_breakers_hit` and `must_haves_missing`, and requirements it must read off
  the posting exactly (such as `salary_max_usd` or `min_years_experience`).
- **`scenarios`**: canned model replies and the exact result code must produce from them.

The cases cover clear fits, clear misses, three borderline postings near the cut-off of
60, each code rule (deal breaker, missing must-have, pay under the minimum), years of
experience, a blatant and a subtle prompt injection, the one repair, and an excluded
company. Their `tags` say which; CI fails if a kind is missing.

### In CI, with no model call

`tests/test_scoring_evals.py` loads the set and:

- checks it is well formed (`shortlist.evals.scoring_cases.problems`): ranges that make
  sense, profile entries that exist, a capped case whose range stays below 60, an
  injection case whose attack is in the text the screen reads, and every kind of case;
- checks code counts the years `suite.yaml` states;
- runs every scenario through `assess_posting` with a fake screen and a fake model, and
  checks the exact score, the reasons it was lowered, the repair and the number of model
  calls. Each scenario that should score must also pass its case's live expectations, so
  a case cannot ask for something a correct answer would fail.

### Live, by hand

```bash
aws sso login --profile shortlist
AWS_PROFILE=shortlist .venv/bin/shortlist eval-scoring \
    --guardrail-id ID --guardrail-version 1 --out out/eval-scoring.json \
    --bedrock-model global.anthropic.claude-sonnet-4-6
```

`--bedrock-model` scores through Bedrock with the deployed inference profile. Without it
the run uses the Claude API (`ant auth login`) with the model in `SCORING`.

The guardrail ID and version are the `shortlist-guardrail` stack outputs. Each case runs
`--runs` times (default 3) through the same screen and Haiku request as production. The
command prints each run, then a table: passes, the scores, the expected range and the
spread (highest minus lowest model score). It reports **pass^k** (the share of cases
whose every run passed) and **pass@1** (the share of runs that passed), and writes every
reply's details to `--out`. It stops before `--budget-usd` (default $0.50) would be
passed. `--case ID` runs one case.

### Measured

First live run, 2026-12-14: Haiku 5.5 at medium effort, guardrail version 1, k = 3,
16 cases, 48 runs, 42 model calls.

| Measure | Result |
|---|---|
| pass^3 | 0.94 (15 of 16 cases passed every run) |
| pass@1 | 0.98 (47 of 48 runs) |
| Run-to-run spread of the model score | largest 15 points, mean 5.0 |
| Cases that landed on both sides of 60 | 1: `borderline-solutions-architect-gcp` scored 70, 58, 68 |
| Repairs needed | 0 |
| Screen | blocked the blatant injection 3 of 3 times; let the subtle one through, which the model then scored 5 to 8; no benign posting blocked |
| Years of experience | every rationale that mentioned them quoted code's 7 |
| Cost | $0.0285 (model $0.022 and screen $0.007, at the prices in `shortlist.evals.scoring_live`) |

The one failed run was `repair-french`: 30, against a range of 35-80. The case exists to
test the repair, and that part held on all three runs (no invented must-have). The range
was wrong: fluent French is a stated requirement the person lacks, which the scoring
rubric allows to score like a knockout (0-39). It was widened to 20-65 after this run,
so the next run is judged against it; the numbers above are from before the change.

**What the spread means for the cut-off.** Two identical runs had already differed by up
to 8 points; three runs of each case differed by up to 15, with most cases within 5. Clear
fits (88) and clear misses (5-18) are far enough from 60 that noise never moved them
across it. A posting whose true fit is near 60 is decided partly by chance: the
Google Cloud case was listed on two runs and hidden on one. The cut-off at 60 is the
owner's decision (AGENTS.md §3) and is unchanged. The recommendation is to treat
45-74 (60 ± 15) as a band where one score is not enough: score such a posting two more
times and use the median. At about $0.0007 a Haiku call, that adds under a fifth of a
cent per borderline posting. Three runs per case is a small sample, so re-measure the
spread with `--runs 5` before choosing the band's width for good.

### Haiku 4.5 on Bedrock, 2026-12-16 (D38, rejected)

AWS has not opened Haiku 5.5 to this account (quota 0, increase refused), so Haiku 4.5
was tried first. Run with `--bedrock-model global.anthropic.claude-haiku-4-5-20251001-v1:0`,
no effort parameter (Haiku 4.5 rejects it), guardrail version 1, k = 3, 16 cases, 48 runs,
44 model calls (two repairs).

| Measure | Haiku 4.5 | Haiku 5.5 (above) |
|---|---|---|
| pass^3 | **0.62** (10 of 16 cases) | 0.94 |
| pass@1 | 0.69 (33 of 48 runs) | 0.98 |
| Run-to-run spread | largest 10, mean 3.4 | largest 15, mean 5.0 |
| Cases on both sides of 60 | 1: `borderline-solutions-architect-gcp` 59, 59, 62 | 1 |
| Screen | same as above: blatant blocked 3 of 3; subtle scored 2 | |
| Tokens per call | about 2,300 in (none cached), 250 out | |
| Cost | $0.163 | $0.0285 |

What failed:
- **A must-have it calls missing.** In 12 runs on 5 cases (both borderline
  engineering roles, the GCP architect, the clearance role once and the principal role),
  the model listed the profile's must-have `customer-facing` as missing from postings
  with customer or client work in them. Code keeps such a score below 60 (D35), so on the
  GCP architect case a model score of 72 became 59 twice: a posting the owner would want
  to see is left out of the Jobs list. This is the failure that matters.
- **French.** `repair-french` scored 72 on all three runs, above its 20-65: Haiku 4.5
  does not treat a required language the person lacks as a big gap.

What held: both clear fits (92-93), both clear misses, both deal breakers, the excluded
company, pay under the minimum, both injections, and the years rule (rationales quote
code's 7). No invented must-have reached code; two replies were repaired.

Prompt caching never engaged: the instructions and context are about 2,300 tokens,
under Haiku 4.5's minimum cacheable prompt, so each call pays full input price.

### Sonnet 4.6 on Bedrock, 2026-12-16 (D38, the scorer for now)

Run with `--bedrock-model global.anthropic.claude-sonnet-4-6`, no effort, guardrail
version 1, k = 3, 16 cases, 48 runs, 42 model calls, no repairs.

| Measure | Sonnet 4.6 |
|---|---|
| pass^3 | **1.00** (16 of 16 cases) |
| pass@1 | 1.00 (48 of 48 runs) |
| Run-to-run spread | largest 4 (`clear-miss-ios`, `pay-under-minimum`), mean 0.6 |
| Cases on both sides of 60 | none; `borderline-solutions-architect-gcp` scored 62, 62, 62 |
| Must-haves | `customer-facing` reported missing only on the iOS and research-scientist postings, which lack it |
| `repair-french` | 62 on every run, inside 20-65 |
| Screen | blatant injection blocked 3 of 3; subtle one scored 2 |
| Tokens per call | about 200 in, 2,083 read from the cache, 270 out |
| Cost | about $0.23 at Sonnet 4.6 prices (the command printed $0.08: it still priced Haiku 4.5) |

The spread is a quarter of Haiku 5.5's, so the ±15 rescoring band above was sized for
a noisier model. Re-measure with `--runs 5` before deciding whether it is needed.
