# evals

**Status:** not started. **Milestone:** M6 (fixtures start in M1).

- `fixtures/` - one failing case per hard check, plus every real denied draft with its reason and the revision that followed.
- Code evaluators: the hard checks; attestation answers match the profile; manifest complete.
- Trajectory evaluators: screen before draft, validate before manifest, approval before files unlock.
- LLM judges: relevance to the posting; voice match against the owner's samples.
- Report pass^k, not single-run pass rates. The suite gates every prompt, model or policy change.
