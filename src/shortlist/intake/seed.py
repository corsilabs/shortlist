"""Seeding ``company_boards`` from a boards file (``shortlist seed-boards``).

The file is a YAML list of the boards to poll, one ``{company, ats, token}`` each.
The owner's real list is ``data/private/boards.yaml`` (git-ignored: it reflects the
job search); ``data/boards.example.yaml`` shows the format with fictional boards.

Seeding owns three things about a board: that it exists, its company name, and
that it is enabled. It never writes the poller's columns (``etag``,
``last_polled_at``, ``last_status``, ``failures``, ``next_poll_after``), so seeding
again never makes a board forget its ETag or its back-off. A board that left the
file stays as it is unless the plan is made with ``disable_missing``; it is then
disabled, never deleted, because its postings refer to it.

A board's row ID is derived from ``ats/token``, so seeding the same file into an
empty database twice gives the same IDs.
"""

import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Literal, Protocol

import yaml
from pydantic import TypeAdapter, ValidationError

from shortlist._base import FrozenModel
from shortlist.discovery.models import Ats, BoardToken
from shortlist.intake.store import BoardRow

_BOARD_IDS = uuid.uuid5(uuid.NAMESPACE_URL, "https://github.com/corsilabs/shortlist/company-boards")

Action = Literal["insert", "update", "enable", "disable"]


class BoardsFileError(ValueError):
    """The boards file cannot be used. The message names the entry, not its contents."""


class BoardEntry(FrozenModel):
    """One board in the boards file."""

    company: str
    ats: Ats
    token: BoardToken

    @property
    def key(self) -> tuple[Ats, str]:
        return (self.ats, self.token)


def board_id(ats: str, token: str) -> str:
    """The same ID every time for the same board."""
    return str(uuid.uuid5(_BOARD_IDS, f"{ats}/{token}"))


def load_boards_file(path: Path) -> list[BoardEntry]:
    """Every board in the file, refusing a malformed entry or the same board twice."""
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        raise BoardsFileError(f"{path}: cannot be read as YAML ({type(error).__name__})") from error
    if not isinstance(raw, list):
        raise BoardsFileError(f"{path}: expected a list of boards")
    try:
        entries = TypeAdapter(list[BoardEntry]).validate_python(raw)
    except ValidationError as error:
        where = sorted({str(detail["loc"][0]) for detail in error.errors() if detail["loc"]})
        raise BoardsFileError(f"{path}: invalid entries at index {', '.join(where)}") from error
    seen: set[tuple[Ats, str]] = set()
    for index, entry in enumerate(entries):
        if entry.key in seen:
            raise BoardsFileError(f"{path}: entry {index} repeats {entry.ats}/{entry.token}")
        seen.add(entry.key)
    return entries


class BoardChange(FrozenModel):
    action: Action
    ats: Ats
    token: BoardToken
    company: str
    board_id: str
    """The ID a new row gets; an existing row keeps its own."""

    @property
    def name(self) -> str:
        return f"{self.ats}/{self.token}"


class SeedPlan(FrozenModel):
    changes: tuple[BoardChange, ...]
    unchanged: int
    """Boards in the file that are stored exactly as listed."""
    unlisted: int = 0
    """Enabled boards missing from the file, left enabled because disabling was not asked for."""

    def count(self, action: Action) -> int:
        return sum(1 for change in self.changes if change.action == action)

    def summary(self) -> str:
        counts = ", ".join(
            f"{action} {self.count(action)}" for action in ("insert", "update", "enable", "disable")
        )
        return f"{counts}, unchanged {self.unchanged}, unlisted {self.unlisted}"


class BoardCatalog(Protocol):
    """What seeding needs from a store."""

    def all_boards(self) -> Sequence[BoardRow]: ...
    def apply_board_plan(self, plan: SeedPlan) -> None: ...


def plan_seed(
    current: Sequence[BoardRow], wanted: Sequence[BoardEntry], *, disable_missing: bool = False
) -> SeedPlan:
    """What seeding would change, in file order, then the boards to disable.

    ``update`` means the company name changed (and enables the board if it was off);
    ``enable`` means a listed board was disabled and nothing else differs.
    """
    stored = {(row.ats, row.board_token): row for row in current}
    changes: list[BoardChange] = []
    unchanged = 0
    for entry in wanted:
        row = stored.get(entry.key)
        action: Action | None
        if row is None:
            action = "insert"
        elif row.company != entry.company:
            action = "update"
        elif not row.enabled:
            action = "enable"
        else:
            action = None
        if action is None:
            unchanged += 1
            continue
        changes.append(
            BoardChange(
                action=action,
                ats=entry.ats,
                token=entry.token,
                company=entry.company,
                board_id=row.id if row is not None else board_id(entry.ats, entry.token),
            )
        )
    listed = {entry.key for entry in wanted}
    unlisted = 0
    for row in current:
        if (row.ats, row.board_token) in listed or not row.enabled:
            continue
        if disable_missing:
            changes.append(
                BoardChange(
                    action="disable",
                    ats=row.ats,
                    token=row.board_token,
                    company=row.company,
                    board_id=row.id,
                )
            )
        else:
            unlisted += 1
    return SeedPlan(changes=tuple(changes), unchanged=unchanged, unlisted=unlisted)
