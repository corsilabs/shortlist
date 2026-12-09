# Hard-check fixtures

One or more failing cases for each hard check in `docs/architecture.md` §6.

Each file is a small patch applied to a valid example, so the file shows exactly what was broken:

| Field | Meaning |
|---|---|
| `description` | What the case models, in one sentence |
| `target` | `selection` patches `templates/resume_selection.example.json`; `render_input` patches `templates/resume.example.json`; `approved_history` patches a list holding one earlier approved copy of the example render input (check 7); `files` patches the example render input, renders it, and checks the files (checks 8 to 12) |
| `set` | Slash-separated path to new value |
| `delete` | Paths to remove |
| `expected` | `files` only. `original` checks the rendered files against the unpatched example, as when a stale file is attached to a newer draft. Default: the patched input |
| `tamper` | `files` only. Steps that damage a correctly rendered file in a way the real renderers cannot, such as adding a table or white text. Each `kind` is implemented in the test harness; `pdf_append` and `pdf_replace` carry the Typst source that does the damage |
| `expect.check` | The hard check that must fail |
| `expect.codes` | The issue codes that check must report, sorted |

No other check may fail on the same case, so each fixture isolates one rule. `tests/test_hard_check_fixtures.py` runs them all and fails if any of the 12 checks has no fixture.
