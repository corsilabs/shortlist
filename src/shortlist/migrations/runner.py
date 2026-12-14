"""Applies the versioned SQL migrations to Aurora through the RDS Data API (D36).

Migrations are the files ``sql/NNNN_name.sql`` in this package, numbered from 0001 with no
gaps. Each one runs once, in its own transaction, and is recorded in ``schema_migrations``
with a SHA-256 checksum of its text. On every run:

- a migration the table already holds is checked against its checksum, and an edited one
  stops the run: a deployed migration is history, so a change is a new migration;
- a new migration is applied, in order, and recorded in the same transaction, so it either
  lands whole or not at all;
- a version the table holds but this code does not know is reported, not treated as an
  error. CloudFormation runs the previous code again when it rolls a deploy back, and that
  code must not fail on the newer schema. Migrations are therefore forward-only and
  additive.

The client is passed in, so this module needs no AWS SDK and tests need no network. In
production it is a ``boto3`` ``rds-data`` client. Only ``shortlist.migrations`` ships in the
Lambda, so this package imports nothing else from the project.
"""

import time
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from hashlib import sha256
from importlib import resources
from importlib.resources.abc import Traversable
from typing import Any, Protocol

MIGRATIONS_TABLE = """create table if not exists schema_migrations (
  version     text primary key,
  name        text not null,
  checksum    text not null,
  applied_at  timestamptz not null default now()
)"""

_RECORD = (
    "insert into schema_migrations (version, name, checksum) values (:version, :name, :checksum)"
)
_APPLIED = "select version, checksum from schema_migrations order by version"

# Aurora takes about 15 seconds to resume from a pause, 30 or more after a day paused. The
# Data API answers DatabaseResumingException until it is up.
RESUME_ATTEMPTS = 20
RESUME_DELAY_SECONDS = 6.0


class MigrationError(Exception):
    """The migrations cannot be applied as they stand."""


class DataApiClient(Protocol):
    def execute_statement(self, **kwargs: Any) -> Mapping[str, Any]: ...
    def begin_transaction(self, **kwargs: Any) -> Mapping[str, Any]: ...
    def commit_transaction(self, **kwargs: Any) -> Mapping[str, Any]: ...
    def rollback_transaction(self, **kwargs: Any) -> Mapping[str, Any]: ...


@dataclass(frozen=True)
class Migration:
    version: str
    """Four digits, from 0001."""
    name: str
    sql: str

    @property
    def checksum(self) -> str:
        return sha256(self.sql.encode("utf-8")).hexdigest()

    def statements(self) -> list[str]:
        return split_statements(self.sql)


@dataclass(frozen=True)
class Result:
    applied: tuple[str, ...]
    """Versions applied by this run, in order."""
    unknown: tuple[str, ...]
    """Versions recorded in the database that this code does not have."""


def _parse_name(filename: str) -> tuple[str, str] | None:
    stem, dot, extension = filename.partition(".")
    version, underscore, name = stem.partition("_")
    if extension != "sql" or not dot or not underscore:
        return None
    if len(version) != 4 or not version.isdigit():
        return None
    if not name or not all(c.islower() or c.isdigit() or c == "_" for c in name):
        return None
    return version, name


def load_migrations(directory: Traversable | None = None) -> list[Migration]:
    """Read the migrations in order, and refuse a misnamed file or a gap in the numbers."""
    folder = directory if directory is not None else resources.files("shortlist.migrations") / "sql"
    migrations: list[Migration] = []
    for entry in sorted(folder.iterdir(), key=lambda item: item.name):
        if not entry.is_file():
            continue
        parsed = _parse_name(entry.name)
        if parsed is None:
            raise MigrationError(f"{entry.name} is not named NNNN_lower_snake.sql")
        version, name = parsed
        migrations.append(Migration(version, name, entry.read_text(encoding="utf-8")))
    expected = [f"{number:04d}" for number in range(1, len(migrations) + 1)]
    found = [migration.version for migration in migrations]
    if found != expected:
        raise MigrationError(f"migrations must be numbered {expected}, found {found}")
    return migrations


def split_statements(sql: str) -> list[str]:
    """Split SQL into statements at semicolons outside quotes, dropping ``--`` comments.

    The Data API runs one statement per call. Dollar quoting and block comments are refused
    rather than half-understood; no migration so far needs them.
    """
    statements: list[str] = []
    current: list[str] = []
    quote: str | None = None
    index = 0
    while index < len(sql):
        char = sql[index]
        pair = sql[index : index + 2]
        if quote is not None:
            current.append(char)
            if char == quote:
                quote = None
        elif char in "'\"":
            quote = char
            current.append(char)
        elif pair == "--":
            end = sql.find("\n", index)
            index = len(sql) if end == -1 else end
            continue
        elif pair == "/*" or char == "$":
            raise MigrationError("block comments and dollar quoting are not supported")
        elif char == ";":
            statements.append("".join(current))
            current = []
        else:
            current.append(char)
        index += 1
    if quote is not None:
        raise MigrationError("unterminated quote")
    statements.append("".join(current))
    return [statement.strip() for statement in statements if statement.strip()]


def _error_code(error: Exception) -> str | None:
    response = getattr(error, "response", None)
    if isinstance(response, Mapping):
        details = response.get("Error")
        if isinstance(details, Mapping):
            code = details.get("Code")
            return code if isinstance(code, str) else None
    return None


@dataclass
class DataApi:
    """One database, reached through the Data API, waiting for it to resume if paused."""

    client: DataApiClient
    cluster_arn: str
    secret_arn: str
    database: str
    sleep: Callable[[float], None] = field(default=time.sleep)

    def _call(self, method: Callable[..., Mapping[str, Any]], **kwargs: Any) -> Mapping[str, Any]:
        target = {"resourceArn": self.cluster_arn, "secretArn": self.secret_arn}
        for attempt in range(1, RESUME_ATTEMPTS + 1):
            try:
                return method(**target, **kwargs)
            except Exception as error:
                if _error_code(error) != "DatabaseResumingException" or attempt == RESUME_ATTEMPTS:
                    raise
                self.sleep(RESUME_DELAY_SECONDS)
        raise AssertionError("unreachable")  # pragma: no cover

    def execute(
        self,
        sql: str,
        transaction_id: str | None = None,
        parameters: Sequence[Mapping[str, Any]] = (),
    ) -> Mapping[str, Any]:
        kwargs: dict[str, Any] = {"database": self.database, "sql": sql}
        if transaction_id is not None:
            kwargs["transactionId"] = transaction_id
        if parameters:
            kwargs["parameters"] = list(parameters)
        return self._call(self.client.execute_statement, **kwargs)

    def begin(self) -> str:
        response = self._call(self.client.begin_transaction, database=self.database)
        return str(response["transactionId"])

    def commit(self, transaction_id: str) -> None:
        self._call(self.client.commit_transaction, transactionId=transaction_id)

    def rollback(self, transaction_id: str) -> None:
        self._call(self.client.rollback_transaction, transactionId=transaction_id)


def _text(value: str) -> dict[str, Any]:
    return {"stringValue": value}


def _applied(api: DataApi) -> dict[str, str]:
    records = api.execute(_APPLIED).get("records", [])
    return {row[0]["stringValue"]: row[1]["stringValue"] for row in records}


def migrate(api: DataApi, migrations: Sequence[Migration]) -> Result:
    """Apply every migration the database does not have yet, each in one transaction."""
    api.execute(MIGRATIONS_TABLE)
    recorded = _applied(api)
    known = {migration.version for migration in migrations}
    applied: list[str] = []
    for migration in migrations:
        if migration.version in recorded:
            if recorded[migration.version] != migration.checksum:
                raise MigrationError(
                    f"migration {migration.version}_{migration.name} was edited after it was "
                    "applied; restore it and add a new migration instead"
                )
            continue
        transaction = api.begin()
        try:
            for statement in migration.statements():
                api.execute(statement, transaction)
            api.execute(
                _RECORD,
                transaction,
                [
                    {"name": "version", "value": _text(migration.version)},
                    {"name": "name", "value": _text(migration.name)},
                    {"name": "checksum", "value": _text(migration.checksum)},
                ],
            )
            api.commit(transaction)
        except BaseException:
            # The original error is the one worth reporting; a failed rollback adds nothing,
            # and the Data API ends an abandoned transaction on its own.
            with suppress(Exception):
                api.rollback(transaction)
            raise
        applied.append(migration.version)
    unknown = tuple(sorted(set(recorded) - known))
    return Result(tuple(applied), unknown)
