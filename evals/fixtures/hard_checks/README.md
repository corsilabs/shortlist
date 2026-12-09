# Hard-check fixtures

One or more failing cases for each hard check in `docs/architecture.md` §6.

Each file is a small patch applied to a valid example, so the file shows exactly what was broken:

| Field | Meaning |
|---|---|
| `description` | What the case models, in one sentence |
| `target` | `selection` patches `templates/resume_selection.example.json`; `render_input` patches `templates/resume.example.json` |
| `set` | Slash-separated path to new value |
| `delete` | Paths to remove |
| `expect.check` | The hard check that must fail |
| `expect.codes` | The issue codes that check must report, sorted |

No other check may fail on the same case, so each fixture isolates one rule. `tests/test_hard_check_fixtures.py` runs them all and fails if any check from 1 to 6 has no fixture.
