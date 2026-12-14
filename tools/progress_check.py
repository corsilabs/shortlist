"""Pull-request rule: every pull request updates the progress record, or says why not.

The progress record is ``AGENTS.md`` section 7, the first thing a fresh agent
session reads. A pull request passes when it changes that section, or when its
description has a line like

    Progress: no change - <a reason of at least ten characters>

Dependabot's pull requests are exempt: they never change progress. Text inside
an HTML comment does not count, so the template's example cannot pass for one.

CI runs this with the base and head commits; the description and author come in
through the environment, never through the shell command line.
"""

import argparse
import os
import re
import subprocess
import sys

AGENTS = "AGENTS.md"
SECTION = "## 7."
# A hyphen, en dash, em dash or colon may separate "no change" from the reason.
NOTE = re.compile(
    r"^\s*progress:\s*no change\s*[-\u2013\u2014:]\s*(?P<reason>\S.{9,})$", re.I | re.M
)
COMMENT = re.compile(r"<!--.*?-->", re.S)
EXEMPT_AUTHORS = frozenset({"dependabot[bot]"})

HOW_TO_PASS = (
    f"Update the progress record ({AGENTS} section 7) in this pull request, or add a line "
    "to its description: 'Progress: no change - <why>'."
)


def progress_section(text: str) -> str:
    """Section 7 of AGENTS.md, from its heading up to the next ``## `` heading."""
    lines = text.splitlines()
    for start, line in enumerate(lines):
        if line.startswith(SECTION):
            end = next(
                (i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")),
                len(lines),
            )
            return "\n".join(lines[start:end]).strip()
    return ""


def verdict(base_agents: str, head_agents: str, body: str, author: str) -> tuple[bool, str]:
    if author in EXEMPT_AUTHORS:
        return True, "Dependabot pull request: exempt."
    if progress_section(base_agents) != progress_section(head_agents):
        return True, f"The progress record ({AGENTS} section 7) is updated."
    note = NOTE.search(COMMENT.sub("", body))
    if note:
        return True, f"Progress: no change - {note['reason'].strip()}"
    return False, f"The progress record was not updated. {HOW_TO_PASS}"


def _show(commit: str) -> str:
    result = subprocess.run(
        ["git", "show", f"{commit}:{AGENTS}"], capture_output=True, text=True, check=False
    )
    return result.stdout if result.returncode == 0 else ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", required=True, help="the base commit")
    parser.add_argument("--head", required=True, help="the head commit")
    args = parser.parse_args(argv)
    ok, message = verdict(
        _show(args.base),
        _show(args.head),
        os.environ.get("PR_BODY", ""),
        os.environ.get("PR_AUTHOR", ""),
    )
    print(message if ok else f"::error title=Progress not recorded::{message}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
