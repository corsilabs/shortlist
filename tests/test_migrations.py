"""The schema migrations and the custom resource that applies them (D36).

A fake Data API client stands in for Aurora: it records each call and keeps the
``schema_migrations`` rows, so the runner's bookkeeping is tested without a database.
"""

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from shortlist.migrations.custom_resource import PHYSICAL_ID, handle
from shortlist.migrations.runner import (
    MIGRATIONS_TABLE,
    RESUME_ATTEMPTS,
    DataApi,
    Migration,
    MigrationError,
    load_migrations,
    migrate,
    split_statements,
)

ROOT = Path(__file__).resolve().parent.parent
SQL = ROOT / "src" / "shortlist" / "migrations" / "sql"


class ClientError(Exception):
    """Shaped like botocore's: the error code sits in ``response``."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.response = {"Error": {"Code": code, "Message": code}}


class FakeDataApi:
    def __init__(self, recorded: dict[str, str] | None = None, resuming: int = 0) -> None:
        self.recorded = dict(recorded or {})
        self.resuming = resuming
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.fail_on: str | None = None
        self.pending: dict[str, str] = {}
        self.fail_rollback = False

    def _enter(self, name: str, kwargs: dict[str, Any]) -> None:
        if self.resuming:
            self.resuming -= 1
            raise ClientError("DatabaseResumingException")
        self.calls.append((name, kwargs))
        assert kwargs["resourceArn"] == "cluster-arn"
        assert kwargs["secretArn"] == "secret-arn"

    def execute_statement(self, **kwargs: Any) -> Mapping[str, Any]:
        self._enter("execute", kwargs)
        sql = kwargs["sql"]
        if self.fail_on is not None and self.fail_on in sql:
            raise ClientError("BadRequestException")
        if sql.startswith("select version, checksum"):
            rows = sorted(self.recorded.items())
            return {"records": [[{"stringValue": v}, {"stringValue": c}] for v, c in rows]}
        if sql.startswith("insert into schema_migrations"):
            values = {p["name"]: p["value"]["stringValue"] for p in kwargs["parameters"]}
            self.pending[values["version"]] = values["checksum"]
        return {}

    def begin_transaction(self, **kwargs: Any) -> Mapping[str, Any]:
        self._enter("begin", kwargs)
        self.pending = {}
        return {"transactionId": "tx"}

    def commit_transaction(self, **kwargs: Any) -> Mapping[str, Any]:
        self._enter("commit", kwargs)
        self.recorded.update(self.pending)
        return {}

    def rollback_transaction(self, **kwargs: Any) -> Mapping[str, Any]:
        self._enter("rollback", kwargs)
        self.pending = {}
        if self.fail_rollback:
            raise ClientError("NotFoundException")
        return {}

    def statements(self) -> list[str]:
        return [kwargs["sql"] for name, kwargs in self.calls if name == "execute"]


def api(client: FakeDataApi, sleeps: list[float] | None = None) -> DataApi:
    sink = sleeps if sleeps is not None else []
    return DataApi(client, "cluster-arn", "secret-arn", "shortlist", sleep=sink.append)


TWO = [
    Migration("0001", "first", "create table a (id int);\ncreate table b (id int);\n"),
    Migration("0002", "second", "alter table a add column note text;"),
]


# --- The migration files ---------------------------------------------------------------


def test_the_shipped_migrations_load_in_order() -> None:
    migrations = load_migrations()
    assert [m.version for m in migrations] == ["0001", "0002"]
    assert migrations[0].name == "company_boards_and_postings"
    assert [s.split("(")[0].strip() for s in migrations[0].statements()] == [
        "create table company_boards",
        "create table postings",
    ]
    assert migrations[1].name == "monthly_spend"
    assert [s.split("(")[0].strip() for s in migrations[1].statements()] == [
        "create table monthly_spend",
    ]


def _documented_columns(table: str) -> list[str]:
    text = (ROOT / "docs" / "data-model.md").read_text(encoding="utf-8")
    body = re.search(rf"^{table} \((.*?)^\);", text, re.S | re.M)
    assert body, table
    return _column_names(body.group(1))


def _column_names(body: str) -> list[str]:
    names = []
    for line in body.splitlines():
        line = line.split("--")[0].strip()
        if line and not line.startswith("unique"):
            names.append(line.split()[0])
    return names


def _migrated_columns(table: str) -> list[str]:
    sql = "\n".join(m.sql for m in load_migrations())
    body = re.search(rf"^create table {table} \((.*?)^\);", sql, re.S | re.M)
    assert body, table
    return _column_names(body.group(1))


def test_company_boards_matches_the_data_model() -> None:
    assert _migrated_columns("company_boards") == _documented_columns("company_boards")


def test_postings_matches_the_data_model_except_the_deferred_embedding() -> None:
    documented = _documented_columns("postings")
    assert "embedding" in documented
    assert _migrated_columns("postings") == [c for c in documented if c != "embedding"]


def test_monthly_spend_matches_the_data_model() -> None:
    assert _migrated_columns("monthly_spend") == _documented_columns("monthly_spend")


def test_no_shipped_migration_enables_an_extension_yet() -> None:
    # pgvector waits for B11; turning it on is a decision, not a side effect.
    for migration in load_migrations():
        for statement in migration.statements():
            assert not statement.lower().startswith("create extension"), statement


def test_load_refuses_a_misnamed_file(tmp_path: Path) -> None:
    (tmp_path / "0001_first.sql").write_text("select 1;")
    (tmp_path / "2_second.sql").write_text("select 1;")
    with pytest.raises(MigrationError, match=r"2_second\.sql"):
        load_migrations(tmp_path)


@pytest.mark.parametrize("name", ["0001_Upper.sql", "0001_.sql", "0001_a.txt", "0001.sql"])
def test_load_refuses_names_outside_the_pattern(tmp_path: Path, name: str) -> None:
    (tmp_path / name).write_text("select 1;")
    with pytest.raises(MigrationError, match="NNNN_lower_snake"):
        load_migrations(tmp_path)


def test_load_refuses_a_gap_in_the_numbers(tmp_path: Path) -> None:
    (tmp_path / "0001_first.sql").write_text("select 1;")
    (tmp_path / "0003_third.sql").write_text("select 1;")
    with pytest.raises(MigrationError, match="numbered"):
        load_migrations(tmp_path)


def test_load_skips_folders(tmp_path: Path) -> None:
    (tmp_path / "0001_first.sql").write_text("select 1;")
    (tmp_path / "__pycache__").mkdir()
    assert [m.version for m in load_migrations(tmp_path)] == ["0001"]


# --- Splitting statements --------------------------------------------------------------


def test_split_drops_comments_and_keeps_semicolons_inside_quotes() -> None:
    sql = "-- heading; not a statement\ncreate table a (x text default 'a;b'); -- tail\n\n"
    sql += 'select "odd;name" from a;'
    assert split_statements(sql) == [
        "create table a (x text default 'a;b')",
        'select "odd;name" from a',
    ]


def test_split_keeps_a_last_statement_without_a_semicolon() -> None:
    assert split_statements("select 1;\nselect 2") == ["select 1", "select 2"]


def test_split_handles_a_comment_at_the_very_end() -> None:
    assert split_statements("select 1; -- done") == ["select 1"]


@pytest.mark.parametrize("sql", ["do $$ begin end $$;", "/* note */ select 1;"])
def test_split_refuses_what_it_cannot_parse_safely(sql: str) -> None:
    with pytest.raises(MigrationError, match="not supported"):
        split_statements(sql)


def test_split_refuses_an_unterminated_quote() -> None:
    with pytest.raises(MigrationError, match="unterminated"):
        split_statements("select 'oops;")


# --- Applying them ---------------------------------------------------------------------


def test_a_fresh_database_gets_every_migration_each_in_one_transaction() -> None:
    client = FakeDataApi()
    result = migrate(api(client), TWO)
    assert result.applied == ("0001", "0002")
    assert result.unknown == ()
    assert [name for name, _ in client.calls] == [
        "execute",  # the bookkeeping table
        "execute",  # what is recorded
        "begin",
        "execute",
        "execute",
        "execute",  # record 0001
        "commit",
        "begin",
        "execute",
        "execute",  # record 0002
        "commit",
    ]
    assert client.statements()[0] == MIGRATIONS_TABLE
    assert client.recorded == {"0001": TWO[0].checksum, "0002": TWO[1].checksum}
    in_transaction = [kw for name, kw in client.calls if name == "execute"][2:]
    assert all(kw["transactionId"] == "tx" for kw in in_transaction)
    assert all(kw["database"] == "shortlist" for kw in in_transaction)


def test_a_second_run_applies_nothing() -> None:
    client = FakeDataApi()
    migrate(api(client), TWO)
    again = FakeDataApi(client.recorded)
    result = migrate(api(again), TWO)
    assert result.applied == ()
    assert [name for name, _ in again.calls] == ["execute", "execute"]


def test_only_the_new_migration_is_applied() -> None:
    client = FakeDataApi({"0001": TWO[0].checksum})
    assert migrate(api(client), TWO).applied == ("0002",)
    assert "create table a (id int)" not in client.statements()


def test_an_edited_migration_stops_the_run_before_anything_is_applied() -> None:
    client = FakeDataApi({"0001": "an older checksum"})
    with pytest.raises(MigrationError, match="0001_first was edited"):
        migrate(api(client), TWO)
    assert not any(name == "begin" for name, _ in client.calls)


def test_a_newer_database_is_reported_not_refused() -> None:
    # A CloudFormation rollback runs the older code against the newer schema.
    client = FakeDataApi({"0001": TWO[0].checksum, "0002": TWO[1].checksum, "0003": "x"})
    result = migrate(api(client), TWO)
    assert result == type(result)(applied=(), unknown=("0003",))


def test_a_failing_statement_rolls_its_migration_back_and_stops() -> None:
    client = FakeDataApi()
    client.fail_on = "alter table a"
    with pytest.raises(ClientError):
        migrate(api(client), TWO)
    assert client.recorded == {"0001": TWO[0].checksum}
    assert client.calls[-1][0] == "rollback"


def test_a_failed_rollback_does_not_hide_the_original_error() -> None:
    client = FakeDataApi()
    client.fail_on = "create table b"
    client.fail_rollback = True
    with pytest.raises(ClientError, match="BadRequestException"):
        migrate(api(client), TWO)
    assert client.recorded == {}


def test_a_paused_database_is_waited_for() -> None:
    client = FakeDataApi(resuming=3)
    sleeps: list[float] = []
    assert migrate(api(client, sleeps), TWO).applied == ("0001", "0002")
    assert len(sleeps) == 3


def test_a_database_that_never_resumes_fails() -> None:
    client = FakeDataApi(resuming=RESUME_ATTEMPTS)
    sleeps: list[float] = []
    with pytest.raises(ClientError, match="DatabaseResumingException"):
        migrate(api(client, sleeps), TWO)
    assert len(sleeps) == RESUME_ATTEMPTS - 1


def test_other_errors_are_not_retried() -> None:
    class Broken(FakeDataApi):
        def execute_statement(self, **kwargs: Any) -> Mapping[str, Any]:
            raise RuntimeError("no response attribute")

    sleeps: list[float] = []
    with pytest.raises(RuntimeError):
        migrate(api(Broken(), sleeps), TWO)
    assert sleeps == []


# --- The custom resource ---------------------------------------------------------------


def event(request_type: str, **extra: Any) -> dict[str, Any]:
    return {
        "RequestType": request_type,
        "ResponseURL": "https://example.invalid/response",
        "StackId": "stack",
        "RequestId": "request",
        "LogicalResourceId": "Schema",
        "ResourceProperties": {
            "ServiceToken": "lambda-arn",
            "ClusterArn": "cluster-arn",
            "SecretArn": "secret-arn",
            "Database": "shortlist",
            "MigrationsHash": "abc",
        },
        **extra,
    }


class Sent:
    def __init__(self) -> None:
        self.replies: list[tuple[str, dict[str, Any]]] = []

    def __call__(self, url: str, body: bytes) -> None:
        self.replies.append((url, json.loads(body)))


@pytest.mark.parametrize("request_type", ["Create", "Update"])
def test_create_and_update_apply_the_migrations_and_reply_success(request_type: str) -> None:
    client, sent = FakeDataApi(), Sent()
    handle(event(request_type), client, sent)
    [(url, reply)] = sent.replies
    assert url == "https://example.invalid/response"
    assert reply == {
        "Status": "SUCCESS",
        "PhysicalResourceId": PHYSICAL_ID,
        "StackId": "stack",
        "RequestId": "request",
        "LogicalResourceId": "Schema",
        "Data": {"Applied": "0001,0002", "Unknown": ""},
    }
    assert set(client.recorded) == {"0001", "0002"}


def test_delete_touches_nothing_and_keeps_the_physical_id() -> None:
    client, sent = FakeDataApi(), Sent()
    handle(event("Delete", PhysicalResourceId="kept"), client, sent)
    [(_, reply)] = sent.replies
    assert reply["Status"] == "SUCCESS"
    assert reply["PhysicalResourceId"] == "kept"
    assert client.calls == []


def test_a_failure_replies_failed_with_the_reason() -> None:
    client, sent = FakeDataApi(), Sent()
    client.fail_on = "create table postings"
    handle(event("Update", PhysicalResourceId=PHYSICAL_ID), client, sent)
    [(_, reply)] = sent.replies
    assert reply["Status"] == "FAILED"
    assert reply["Reason"] == "ClientError: BadRequestException"
    assert "Data" not in reply
    assert client.recorded == {}
