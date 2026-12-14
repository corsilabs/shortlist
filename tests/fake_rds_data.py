"""A fake ``rds-data`` client that runs the store's SQL on SQLite, for tests without AWS.

The schema is the deployed migration itself (``migrations/sql``), run through the
same statement splitter, so a column the store names that the migration lacks
fails here as it would on Aurora. SQLite accepts PostgreSQL's type names, and the
store's statements (upserts, conditional updates, ``case``) mean the same in both.

What differs is translated, and only this:

- ``cast(:name as type)`` becomes ``:name``, and a ``::type`` suffix is dropped:
  SQLite stores the ISO strings, UUIDs and JSON text the store sends as they are.
- ``date_part('epoch', interval)`` is a Python function that reads the interval
  strings the schema uses as defaults (``'6 hours'``).
- Columns the migration declares ``boolean`` come back as ``booleanValue``.

The client keeps the Data API's rules that the store relies on: one transaction at
a time, every statement inside it naming its ID, parameters in Data API shape, and
``numberOfRecordsUpdated`` for writes. It can answer ``DatabaseResumingException``
a set number of times, and fail a statement that contains a given text.
"""

import re
import sqlite3
from collections.abc import Mapping, Sequence
from typing import Any

from shortlist.migrations.runner import load_migrations

_CAST_PARAMETER = re.compile(r"cast\(\s*(:\w+)\s+as\s+\w+\s*\)", re.IGNORECASE)
_SUFFIX_CAST = re.compile(r"::\w+")
_BOOLEAN_COLUMN = re.compile(r"^\s*(\w+)\s+boolean\b", re.IGNORECASE | re.MULTILINE)
_INTERVAL_UNITS = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}

CLUSTER_ARN = "arn:aws:rds:us-east-2:111122223333:cluster:fake"
SECRET_ARN = "arn:aws:secretsmanager:us-east-2:111122223333:secret:fake"
DATABASE = "shortlist"


class ClientError(Exception):
    """Shaped like botocore's: the error code sits in ``response``."""

    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(f"{code}: {message}")
        self.response = {"Error": {"Code": code, "Message": message}}


def translate(sql: str) -> str:
    return _SUFFIX_CAST.sub("", _CAST_PARAMETER.sub(r"\1", sql))


def _epoch(field: str, interval: Any) -> int:
    assert field == "epoch"
    if isinstance(interval, int):
        return interval
    number, unit = str(interval).split()
    return int(number) * _INTERVAL_UNITS[unit.rstrip("s")]


def _value(name: str, value: Mapping[str, Any]) -> Any:
    if value.get("isNull"):
        return None
    (kind, raw), *rest = value.items()
    assert not rest, f"{name}: one value per parameter"
    assert kind in ("stringValue", "longValue", "booleanValue", "doubleValue"), kind
    return raw


def _parameters(parameters: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    names = [p["name"] for p in parameters]
    assert len(names) == len(set(names)), f"parameter named twice: {names}"
    for p in parameters:
        assert set(p) == {"name", "value"}, f"unexpected parameter keys {sorted(p)}"
    return {p["name"]: _value(p["name"], p["value"]) for p in parameters}


class FakeRdsData:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        self.db.execute("pragma foreign_keys = on")
        self.db.create_function("date_part", 2, _epoch, deterministic=True)
        self.booleans: set[str] = set()
        for migration in load_migrations():
            self.booleans.update(_BOOLEAN_COLUMN.findall(migration.sql))
            for statement in migration.statements():
                self.db.execute(statement)
        self.transaction: str | None = None
        self.transactions = 0
        self.calls: list[str] = []
        self.statements: list[tuple[str, list[Mapping[str, Any]]]] = []
        self.resuming = 0
        self.fail_on: str | None = None
        self.fail_commit = False

    def _enter(self, name: str, kwargs: Mapping[str, Any]) -> None:
        if self.resuming:
            self.resuming -= 1
            raise ClientError("DatabaseResumingException", "the database is resuming")
        self.calls.append(name)
        assert kwargs["resourceArn"] == CLUSTER_ARN
        assert kwargs["secretArn"] == SECRET_ARN

    def _in_transaction(self, kwargs: Mapping[str, Any]) -> None:
        given = kwargs.get("transactionId")
        if self.transaction is not None:
            # On the Data API a statement without the ID runs on another connection, and
            # would not see, or be part of, the open transaction.
            assert given == self.transaction, "statement outside the open transaction"
        else:
            assert given is None, "statement names a transaction that is not open"

    def _run(self, sql: str, values: dict[str, Any]) -> sqlite3.Cursor:
        if self.fail_on is not None and self.fail_on in sql:
            raise ClientError("BadRequestException", "statement failed")
        try:
            return self.db.execute(translate(sql), values)
        except sqlite3.Error as error:
            raise ClientError("BadRequestException", str(error)) from error

    def _field(self, column: str, value: Any) -> dict[str, Any]:
        if value is None:
            return {"isNull": True}
        if column in self.booleans:
            return {"booleanValue": bool(value)}
        if isinstance(value, int):
            return {"longValue": value}
        if isinstance(value, float):
            return {"doubleValue": value}
        return {"stringValue": value}

    def execute_statement(self, **kwargs: Any) -> Mapping[str, Any]:
        self._enter("execute_statement", kwargs)
        assert kwargs["database"] == DATABASE
        assert set(kwargs) <= {
            "resourceArn",
            "secretArn",
            "database",
            "sql",
            "parameters",
            "transactionId",
        }
        self._in_transaction(kwargs)
        parameters = kwargs.get("parameters", [])
        self.statements.append((kwargs["sql"], parameters))
        cursor = self._run(kwargs["sql"], _parameters(parameters))
        if cursor.description is None:
            return {"numberOfRecordsUpdated": cursor.rowcount, "records": []}
        columns = [column[0] for column in cursor.description]
        records = [
            [self._field(column, value) for column, value in zip(columns, row, strict=True)]
            for row in cursor.fetchall()
        ]
        return {"numberOfRecordsUpdated": 0, "records": records}

    def batch_execute_statement(self, **kwargs: Any) -> Mapping[str, Any]:
        self._enter("batch_execute_statement", kwargs)
        assert kwargs["database"] == DATABASE
        self._in_transaction(kwargs)
        sets = kwargs["parameterSets"]
        assert sets, "a batch needs at least one parameter set"
        for parameters in sets:
            self.statements.append((kwargs["sql"], parameters))
            self._run(kwargs["sql"], _parameters(parameters))
        return {"updateResults": [{"generatedFields": []} for _ in sets]}

    def begin_transaction(self, **kwargs: Any) -> Mapping[str, Any]:
        self._enter("begin_transaction", kwargs)
        assert kwargs["database"] == DATABASE
        assert self.transaction is None, "one transaction at a time"
        self.transactions += 1
        self.transaction = f"tx-{self.transactions}"
        self.db.execute("begin")
        return {"transactionId": self.transaction}

    def commit_transaction(self, **kwargs: Any) -> Mapping[str, Any]:
        self._enter("commit_transaction", kwargs)
        assert kwargs["transactionId"] == self.transaction
        if self.fail_commit:
            raise ClientError("BadRequestException", "commit failed")
        self.db.execute("commit")
        self.transaction = None
        return {"transactionStatus": "Transaction Committed"}

    def rollback_transaction(self, **kwargs: Any) -> Mapping[str, Any]:
        self._enter("rollback_transaction", kwargs)
        assert kwargs["transactionId"] == self.transaction
        self.db.execute("rollback")
        self.transaction = None
        return {"transactionStatus": "Rollback Complete"}

    def rows(self, sql: str) -> list[tuple[Any, ...]]:
        """Read the database directly, for assertions."""
        return list(self.db.execute(sql).fetchall())
