"""Seeding ``company_boards`` from a boards file, and the ``seed-boards`` command.

The command runs against the Data API store over the SQLite-backed fake client,
so the upsert is checked against the deployed schema. Boards are fictional
(``data/boards.example.yaml``).
"""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from fake_rds_data import CLUSTER_ARN, DATABASE, SECRET_ARN, FakeRdsData
from shortlist import cli
from shortlist.intake import BoardRow
from shortlist.intake.dataapi_store import DataApi, DataApiPostingStore, StoreConfigurationError
from shortlist.intake.seed import (
    BoardEntry,
    BoardsFileError,
    board_id,
    load_boards_file,
    plan_seed,
)
from test_intake_store import insert_board

EXAMPLE = Path(__file__).resolve().parent.parent / "data" / "boards.example.yaml"
NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


def entry(token: str, company: str = "Contoso Analytics", ats: str = "lever") -> BoardEntry:
    return BoardEntry.model_validate({"company": company, "ats": ats, "token": token})


def row(token: str, company: str = "Contoso Analytics", **changes: object) -> BoardRow:
    fields = {
        "id": board_id("lever", token),
        "company": company,
        "ats": "lever",
        "board_token": token,
    }
    return BoardRow.model_validate({**fields, **changes})


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "boards.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_the_example_file_loads() -> None:
    boards = load_boards_file(EXAMPLE)
    assert [b.key for b in boards] == [
        ("lever", "contoso"),
        ("greenhouse", "fabrikam"),
        ("ashby", "northwind-ai"),
    ]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("boards: []\n", "expected a list"),
        ("- {company: X, ats: workday, token: x}\n", "index 0"),
        ("- {company: X, ats: lever, token: ../admin}\n", "index 0"),
        ("- {company: X, ats: lever, token: x, url: y}\n", "index 0"),
        ("- {company: X, ats: lever, token: x}\n- {company: Y, ats: lever, token: x}\n", "repeats"),
        ("- [unclosed\n", "cannot be read"),
    ],
)
def test_a_bad_boards_file_is_refused(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(BoardsFileError, match=message):
        load_boards_file(write(tmp_path, text))


def test_a_missing_boards_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(BoardsFileError, match="cannot be read"):
        load_boards_file(tmp_path / "absent.yaml")


def test_board_ids_are_stable_and_distinct() -> None:
    assert board_id("lever", "a") == board_id("lever", "a")
    assert board_id("lever", "a") != board_id("ashby", "a")


def test_the_plan_inserts_updates_enables_and_leaves_the_rest() -> None:
    current = [
        row("same"),
        row("renamed", company="Old Name"),
        row("off", enabled=False),
        row("unlisted"),
        row("unlisted-off", enabled=False),
    ]
    wanted = [entry("new"), entry("same"), entry("renamed"), entry("off")]
    plan = plan_seed(current, wanted)
    assert [(c.action, c.token) for c in plan.changes] == [
        ("insert", "new"),
        ("update", "renamed"),
        ("enable", "off"),
    ]
    assert plan.changes[0].board_id == board_id("lever", "new")
    assert (plan.unchanged, plan.unlisted) == (1, 1)
    assert plan.summary() == "insert 1, update 1, enable 1, disable 0, unchanged 1, unlisted 1"


def test_the_plan_disables_unlisted_boards_only_when_asked() -> None:
    current = [row("unlisted"), row("unlisted-off", enabled=False)]
    plan = plan_seed(current, [], disable_missing=True)
    assert [(c.action, c.token) for c in plan.changes] == [("disable", "unlisted")]
    assert plan.unlisted == 0


def catalog(monkeypatch: pytest.MonkeyPatch, boards: tuple[BoardRow, ...] = ()) -> FakeRdsData:
    fake = FakeRdsData()
    for board in boards:
        insert_board(fake, board)
    store = DataApiPostingStore(DataApi(fake, CLUSTER_ARN, SECRET_ARN, DATABASE))
    monkeypatch.setattr(cli, "board_catalog", lambda: store)
    return fake


def stored(fake: FakeRdsData) -> list[tuple[object, ...]]:
    return fake.rows(
        "select ats, board_token, company, enabled, discovered_via from company_boards"
        " order by ats, board_token"
    )


def test_seed_boards_writes_the_example_and_is_idempotent(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = catalog(monkeypatch)
    assert cli.main(["seed-boards", str(EXAMPLE)]) == 0
    out = capsys.readouterr().out
    assert "insert lever/contoso" in out
    assert "3 boards in boards.example.yaml: insert 3," in out
    assert stored(fake) == [
        ("ashby", "northwind-ai", "Northwind AI", 1, "manual"),
        ("greenhouse", "fabrikam", "Fabrikam Robotics", 1, "manual"),
        ("lever", "contoso", "Contoso Analytics", 1, "manual"),
    ]
    assert fake.rows("select id from company_boards where board_token = 'contoso'") == [
        (board_id("lever", "contoso"),)
    ]

    assert cli.main(["seed-boards", str(EXAMPLE)]) == 0
    assert "insert 0, update 0, enable 0, disable 0, unchanged 3" in capsys.readouterr().out


def test_dry_run_prints_the_changes_and_writes_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = catalog(monkeypatch)
    assert cli.main(["seed-boards", str(EXAMPLE), "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "would insert ashby/northwind-ai" in out
    assert "dry run: nothing written" in out
    assert stored(fake) == []
    assert "begin_transaction" not in fake.calls


def test_seeding_again_keeps_what_the_poller_wrote(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    polled = BoardRow(
        id=board_id("lever", "contoso"),
        company="Contoso (old name)",
        ats="lever",
        board_token="contoso",
        etag='W/"v7"',
        last_polled_at=NOW,
        last_status=429,
        enabled=False,
        failures=2,
        next_poll_after=NOW + timedelta(hours=1),
    )
    fake = catalog(monkeypatch, (polled,))
    assert cli.main(["seed-boards", str(EXAMPLE)]) == 0
    assert "update lever/contoso" in capsys.readouterr().out
    assert fake.rows(
        "select company, enabled, etag, last_polled_at, last_status, failures, next_poll_after"
        " from company_boards where board_token = 'contoso'"
    ) == [
        (
            "Contoso Analytics",
            1,
            'W/"v7"',
            NOW.isoformat(),
            429,
            2,
            (NOW + timedelta(hours=1)).isoformat(),
        )
    ]


def test_unlisted_boards_are_disabled_only_with_the_flag(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    extra = BoardRow(id=board_id("ashby", "gone"), company="Gone", ats="ashby", board_token="gone")
    fake = catalog(monkeypatch, (extra,))
    assert cli.main(["seed-boards", str(EXAMPLE)]) == 0
    assert "unlisted 1" in capsys.readouterr().out
    assert fake.rows("select enabled from company_boards where board_token = 'gone'") == [(1,)]

    assert cli.main(["seed-boards", str(EXAMPLE), "--disable-missing"]) == 0
    assert "disable ashby/gone" in capsys.readouterr().out
    assert fake.rows("select enabled from company_boards where board_token = 'gone'") == [(0,)]


def test_a_database_error_is_reported_by_code_and_rolls_back(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fake = catalog(monkeypatch)
    fake.fail_on = "enabled = false"
    extra = BoardRow(id=board_id("ashby", "gone"), company="Gone", ats="ashby", board_token="gone")
    insert_board(fake, extra)
    assert cli.main(["seed-boards", str(EXAMPLE), "--disable-missing"]) == 1
    err = capsys.readouterr().err
    assert "BadRequestException" in err
    assert CLUSTER_ARN not in err
    assert fake.calls[-1] == "rollback_transaction"
    assert stored(fake) == [("ashby", "gone", "Gone", 1, None)]


def test_a_bad_file_or_missing_settings_exit_one(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    catalog(monkeypatch)
    assert cli.main(["seed-boards", str(tmp_path / "absent.yaml")]) == 1
    assert "cannot be read" in capsys.readouterr().err

    def unset() -> DataApiPostingStore:
        raise StoreConfigurationError("the environment variable DB_NAME is not set")

    monkeypatch.setattr(cli, "board_catalog", unset)
    assert cli.main(["seed-boards", str(EXAMPLE)]) == 1
    assert "DB_NAME" in capsys.readouterr().err


def test_the_default_catalog_reads_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DB_CLUSTER_ARN", raising=False)
    with pytest.raises(StoreConfigurationError, match="DB_CLUSTER_ARN"):
        cli.board_catalog()
