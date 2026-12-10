## What changed and why

<!-- One or two sentences. Link the decision (D-number) or open question (B-number) if there is one. -->

## How it was checked

<!-- Tests added or changed, commands run, files rendered. -->

## Checklist

- [ ] Tests were written before the code for any validator or hard check
- [ ] `ruff check .`, `ruff format --check .`, `mypy` and `pytest` pass locally
- [ ] No personal data, secrets or real resume content in the diff (`data/private/` and `out/` stay ignored)
- [ ] Docs updated in the same change if a decision changed (`docs/decisions.md`, `docs/architecture.md`)
- [ ] None of the non-negotiable rules in `AGENTS.md` §2 is weakened
