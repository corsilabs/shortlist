# Contributing

This is a one-person portfolio project that is run as if it were an enterprise application.
The process below applies to every change, including the owner's and an AI agent's.

Read [AGENTS.md](AGENTS.md) first. Its non-negotiable rules outrank anything here.

## Workflow

1. **Branch from `main`.** Name the branch for the change, for example `m2-greenhouse-poller`.
   Nobody pushes to `main` directly.
2. **Keep the change small and single-purpose.** One concern per pull request.
3. **Write the test first** for any validator or hard check, and see it fail before you write
   the code. For other code, tests arrive in the same pull request.
4. **Run the checks locally** (below) before you push.
5. **Open a pull request** and fill in the template. Continuous integration must pass.
6. **Merge by squash or rebase.** `main` keeps a linear history.

## Checks

```bash
.venv/bin/ruff check .            # lint
.venv/bin/ruff format --check .   # formatting
.venv/bin/mypy                    # strict types, src and tests
.venv/bin/pytest --cov            # tests; fails under 90% coverage
```

To run them on every commit:

```bash
.venv/bin/pre-commit install
```

Continuous integration (`.github/workflows/ci.yml`) runs the same four on Linux, plus a
review of any dependency a pull request adds. All of them are required on `main`.

**Progress record.** Every pull request updates `AGENTS.md` §7 (where the project stands and
what is next) in the same change, or its description has a line
`Progress: no change - <why>`, with a reason of at least ten characters. The `Progress
recorded` check (`.github/workflows/progress.yml`) enforces it and runs again when the
description is edited. Dependabot's pull requests are exempt.

The tests also run on macOS once a week (`.github/workflows/macos-weekly.yml`), because the
owner runs the local pipeline on a Mac. That run is not a required check: macOS runners can
queue for many minutes, and the system itself runs on Linux. A failure emails whoever last
edited that workflow's schedule; fix it in a normal pull request. Run it by hand from the
Actions tab ("Run workflow").
For the CDK app in `infra/` (Node 24, plus Python 3.12 with pip 23 or later: synth bundles the
intake Lambdas with pip, and a test reads their imports; without a host pip, synth uses Docker):

```bash
cd infra && npm ci
npm run lint        # ESLint (typescript-eslint strict, eslint-plugin-awscdk) and Prettier
npm run typecheck   # tsc, strict
npm test            # template tests, including the pinned deploy-role trust policy
npm run synth       # cdk synth with cdk-nag's AWS Solutions checks
```

Continuous integration (`.github/workflows/ci.yml`) runs the Python checks on Linux and macOS,
the infra checks, and a review of any dependency a pull request adds. All of them are required
on `main`.

## Standards

- **Commits:** an imperative subject under 72 characters that says what the change does, then
  a body that says why. No "fix stuff".
- **Python:** 3.12, `ruff` for lint and format (line length 100), `mypy --strict`.
- **Determinism:** rendering is byte-stable. No timestamps, random values or machine paths in
  output.
- **Docs:** when a decision changes, update `docs/decisions.md` and `docs/architecture.md` in
  the same pull request.
- **Infrastructure:** everything is AWS CDK code, deployed by the pipeline. Nothing is created
  by hand in the console.
- **Secrets:** AWS Secrets Manager only. Never in code, config, logs or a pull request.
- **Personal data:** never committed. `data/private/` and `out/` are git-ignored, and a
  pre-commit hook rejects them.

## Dependencies

Add one only when the standard library will not do, and say why in the pull request.
Dependabot proposes updates monthly, at least 7 days after each release. Its minor and patch
updates to development tools (`python-dev-tools`, `infra-dev-tools`) merge on their own once
CI passes; every other update needs the owner's review (D34). If a Dependabot pull request
falls behind `main`, comment `@dependabot rebase` on it.

Three packages are held back by `ignore` rules in
`.github/dependabot.yml`, and are upgraded by hand:

- `typst` stays pinned, because the PDF bytes depend on the compiler version.
- `typescript` stays below 6.1 until typescript-eslint and eslint-plugin-awscdk support newer.
- `@types/node` stays on the Node major in `infra/.node-version`; move both together.

In `infra/`, versions are exact (`.npmrc` sets `save-exact`) and
`package-lock.json` is committed; CI installs with `npm ci`, which refuses a lock that does
not match.
