"""The ``PostingStore`` on Aurora PostgreSQL, through the RDS Data API (D6, D36, D37).

Every method keeps the rules ``store.py`` states, in SQL against the schema of
``migrations/sql/0001_company_boards_and_postings.sql``:

- ``save_poll`` runs in one transaction (BeginTransaction, then CommitTransaction,
  or RollbackTransaction on any error), so an ETag is never saved without the
  postings it describes.
- ``save_assessment`` and ``mark_dispatched`` are single conditional updates: they
  write only while the row's ``content_hash`` is the one assessed, and report
  whether a row changed.
- Values travel only as Data API parameters, never inside the SQL text. UUIDs,
  timestamps, JSON and nullable integers are cast in the SQL (``cast(:x as uuid)``),
  so a null still has a type. A timestamp is sent as ISO 8601 with its UTC offset,
  because the Data API's ``TIMESTAMP`` type hint carries no zone and would depend
  on the session's time zone. Reads cast those columns to text for the same reason.
- A poll that names a board or posting that is not stored raises
  ``MissingRowError`` (a ``KeyError``, as the in-memory store raises) and is rolled
  back whole.

There is no database connection to keep open: each call is one HTTPS request, so
nothing here keeps Aurora from pausing (D6). A paused cluster answers
``DatabaseResumingException`` while it wakes, about 15 s and 30 s or more after a
day asleep (docs/services.md); each call waits that out, for about a minute in
all, then gives up.

``data_api_store(env)`` builds the store from ``DB_CLUSTER_ARN``, ``DB_SECRET_ARN``,
``DB_NAME`` and ``AWS_REGION`` (us-east-2 by default, D33).
"""

import json
import time
import uuid
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any, Protocol

from shortlist.discovery.poll import CLOSE_AFTER_MISSES
from shortlist.intake.seed import SeedPlan
from shortlist.intake.store import (
    AssessmentRecord,
    BoardRow,
    PollRecord,
    PostingRow,
    posting_id,
)

DEFAULT_REGION = "us-east-2"
DATABASE_SETTINGS = ("DB_CLUSTER_ARN", "DB_SECRET_ARN", "DB_NAME")

RETRY_CODES = frozenset({"DatabaseResumingException", "DatabaseUnavailableException"})
"""Answers that mean the database is waking or briefly away, and the statement did not run."""

RESUME_DELAYS: tuple[float, ...] = (1, 2, 4, 8, 8, 8, 8, 8, 8)
"""Seconds between attempts: 55 s in all, past the 30 s a long-paused cluster can take."""

BATCH_SIZE = 100
"""Parameter sets per BatchExecuteStatement call, well inside the request size limit."""

Value = str | int | bool | datetime | Mapping[str, Any] | None
Row = list[Any]


class RdsDataClient(Protocol):
    """The part of boto3's ``rds-data`` client the store uses."""

    def execute_statement(self, **kwargs: Any) -> Mapping[str, Any]: ...
    def batch_execute_statement(self, **kwargs: Any) -> Mapping[str, Any]: ...
    def begin_transaction(self, **kwargs: Any) -> Mapping[str, Any]: ...
    def commit_transaction(self, **kwargs: Any) -> Mapping[str, Any]: ...
    def rollback_transaction(self, **kwargs: Any) -> Mapping[str, Any]: ...


class StoreConfigurationError(ValueError):
    """A database setting is missing. The message names it, never a value."""


class MissingRowError(KeyError):
    """A poll named a board or posting that is not stored. The whole poll is rolled back."""


def error_code(error: Exception) -> str | None:
    """The AWS error code of a botocore ``ClientError``, or None for anything else."""
    response = getattr(error, "response", None)
    if isinstance(response, Mapping):
        details = response.get("Error")
        if isinstance(details, Mapping):
            code = details.get("Code")
            return code if isinstance(code, str) else None
    return None


def parameter(name: str, value: Value) -> dict[str, Any]:
    """One typed Data API parameter. The SQL casts strings that stand for other types."""
    if value is None:
        return {"name": name, "value": {"isNull": True}}
    if isinstance(value, bool):
        return {"name": name, "value": {"booleanValue": value}}
    if isinstance(value, int):
        return {"name": name, "value": {"longValue": value}}
    if isinstance(value, str):
        return {"name": name, "value": {"stringValue": value}}
    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise ValueError(f"{name}: a timestamp without a time zone is ambiguous")
        return {"name": name, "value": {"stringValue": value.astimezone(UTC).isoformat()}}
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return {"name": name, "value": {"stringValue": text}}


def field_value(cell: Mapping[str, Any]) -> Any:
    """The Python value of one Data API result field."""
    if cell.get("isNull"):
        return None
    for kind in ("stringValue", "longValue", "booleanValue", "doubleValue"):
        if kind in cell:
            return cell[kind]
    raise ValueError(f"unexpected Data API field {sorted(cell)}")


@dataclass
class DataApi:
    """One database through the Data API: typed statements, transactions, and resume retries.

    The migrations package has its own small client (D36): it ships alone as a Lambda,
    so the two do not share code.
    """

    client: RdsDataClient
    cluster_arn: str
    secret_arn: str
    database: str
    sleep: Callable[[float], None] = field(default=time.sleep)
    delays: Sequence[float] = RESUME_DELAYS

    def _call(self, method: Callable[..., Mapping[str, Any]], **kwargs: Any) -> Mapping[str, Any]:
        target = {"resourceArn": self.cluster_arn, "secretArn": self.secret_arn}
        for delay in [*self.delays, None]:
            try:
                return method(**target, **kwargs)
            except Exception as error:
                if delay is None or error_code(error) not in RETRY_CODES:
                    raise
                self.sleep(delay)
        raise AssertionError("unreachable")  # pragma: no cover

    def execute(
        self, sql: str, values: Mapping[str, Value] | None = None, transaction: str | None = None
    ) -> Mapping[str, Any]:
        kwargs: dict[str, Any] = {"database": self.database, "sql": sql}
        if values:
            kwargs["parameters"] = [parameter(name, value) for name, value in values.items()]
        if transaction is not None:
            kwargs["transactionId"] = transaction
        return self._call(self.client.execute_statement, **kwargs)

    def query(
        self, sql: str, values: Mapping[str, Value] | None = None, transaction: str | None = None
    ) -> list[Row]:
        records = self.execute(sql, values, transaction).get("records", [])
        return [[field_value(cell) for cell in record] for record in records]

    def updated(self, sql: str, values: Mapping[str, Value], transaction: str | None = None) -> int:
        return int(self.execute(sql, values, transaction).get("numberOfRecordsUpdated", 0))

    def batch(self, sql: str, rows: Sequence[Mapping[str, Value]], transaction: str) -> None:
        for start in range(0, len(rows), BATCH_SIZE):
            sets = [
                [parameter(name, value) for name, value in row.items()]
                for row in rows[start : start + BATCH_SIZE]
            ]
            self._call(
                self.client.batch_execute_statement,
                database=self.database,
                sql=sql,
                parameterSets=sets,
                transactionId=transaction,
            )

    @contextmanager
    def transaction(self) -> Iterator[str]:
        """Commit when the block ends, roll back if it raises."""
        response = self._call(self.client.begin_transaction, database=self.database)
        transaction = str(response["transactionId"])
        try:
            yield transaction
            self._call(self.client.commit_transaction, transactionId=transaction)
        except BaseException:
            # The original error is the one to report, even when the commit itself failed.
            # A transaction left open is ended by the Data API after three minutes.
            with suppress(Exception):
                self._call(self.client.rollback_transaction, transactionId=transaction)
            raise


_BOARD_COLUMNS = """id::text, company, ats, board_token, etag, last_polled_at::text, last_status,
  date_part('epoch', poll_interval)::bigint, enabled, failures, next_poll_after::text"""

_ENABLED_BOARDS = (
    f"select {_BOARD_COLUMNS} from company_boards where enabled order by ats, board_token"
)
_ALL_BOARDS = f"select {_BOARD_COLUMNS} from company_boards order by ats, board_token"

_POSTING_COLUMNS = """id::text, board_id::text, external_id, company, title, location, apply_url,
  content_hash, first_seen_at::text, last_seen_at::text, missed_fetches, status,
  requirements::text, fit_score, fit_rationale, dispatched_hash"""

_BOARD_POSTINGS = f"""select {_POSTING_COLUMNS} from postings
where board_id = cast(:board_id as uuid) order by external_id"""

_GET_POSTING = f"select {_POSTING_COLUMNS} from postings where id = cast(:id as uuid)"

_SAVE_BOARD_POLL = """update company_boards set
  etag = :etag,
  last_polled_at = cast(:polled_at as timestamptz),
  last_status = cast(:last_status as int),
  failures = :failures,
  next_poll_after = cast(:next_poll_after as timestamptz)
where id = cast(:board_id as uuid)"""

_LISTED_IDS = "select external_id from postings where board_id = cast(:board_id as uuid)"

_UPSERT_POSTING = """insert into postings (
  id, board_id, external_id, company, title, location, apply_url, content_hash,
  first_seen_at, last_seen_at, missed_fetches, status
) values (
  cast(:id as uuid), cast(:board_id as uuid), :external_id, :company, :title, :location,
  :apply_url, :content_hash, cast(:first_seen_at as timestamptz),
  cast(:last_seen_at as timestamptz), 0, 'open'
)
on conflict (board_id, external_id) do update set
  company = excluded.company,
  title = excluded.title,
  location = excluded.location,
  apply_url = excluded.apply_url,
  content_hash = excluded.content_hash,
  last_seen_at = excluded.last_seen_at,
  missed_fetches = 0,
  status = case when postings.status = 'closed' then 'open' else postings.status end"""

_SEEN = """update postings set
  last_seen_at = cast(:last_seen_at as timestamptz),
  missed_fetches = 0,
  status = case when status = 'closed' then 'open' else status end
where board_id = cast(:board_id as uuid) and external_id = :external_id"""

_MISSED = """update postings set
  missed_fetches = :missed_fetches,
  status = case when :closes and status = 'open' then 'closed' else status end
where board_id = cast(:board_id as uuid) and external_id = :external_id"""

_SAVE_ASSESSMENT = """update postings set
  requirements = cast(:requirements as jsonb),
  fit_score = cast(:fit_score as int),
  fit_rationale = :fit_rationale,
  dispatched_hash = :dispatched_hash,
  status = case when status = 'closed' then 'closed' else :status end
where id = cast(:id as uuid) and content_hash = :assessed_hash"""

_MARK_DISPATCHED = """update postings set dispatched_hash = :dispatched_hash
where id = cast(:id as uuid) and content_hash = :assessed_hash"""

_PUT_BACK = """update postings set dispatched_hash = null
where id = cast(:id as uuid) and content_hash = :assessed_hash"""

_MONTH_SPEND = "select micros from monthly_spend where month = cast(:month as date)"

# One statement, so two scoring Lambdas adding at once cannot lose either sum.
_ADD_SPEND = """insert into monthly_spend (month, micros, updated_at)
values (cast(:month as date), :micros, cast(:at as timestamptz))
on conflict (month) do update set
  micros = monthly_spend.micros + excluded.micros,
  updated_at = excluded.updated_at
returning micros"""

# Seeding writes only what the boards file owns. The poller's columns (etag,
# last_polled_at, last_status, failures, next_poll_after) are never named here.
_UPSERT_BOARD = """insert into company_boards
  (id, company, ats, board_token, enabled, discovered_via)
values (cast(:id as uuid), :company, :ats, :board_token, true, 'manual')
on conflict (ats, board_token) do update set company = excluded.company, enabled = true"""

_DISABLE_BOARD = """update company_boards set enabled = false
where ats = :ats and board_token = :board_token"""


def _timestamp(text: str | None) -> datetime | None:
    return None if text is None else datetime.fromisoformat(text)


def _board(row: Row) -> BoardRow:
    (id_, company, ats, token, etag, polled, status, interval, enabled, failures, after) = row
    return BoardRow(
        id=id_,
        company=company,
        ats=ats,
        board_token=token,
        etag=etag,
        last_polled_at=_timestamp(polled),
        last_status=status,
        poll_interval=timedelta(seconds=interval),
        enabled=enabled,
        failures=failures,
        next_poll_after=_timestamp(after),
    )


def _posting(row: Row) -> PostingRow:
    (id_, board, external, company, title, location, url, content_hash) = row[:8]
    (first, last, missed, status, requirements, score, rationale, dispatched) = row[8:]
    return PostingRow(
        id=id_,
        board_id=board,
        external_id=external,
        company=company,
        title=title,
        location=location,
        apply_url=url,
        content_hash=content_hash,
        first_seen_at=datetime.fromisoformat(first),
        last_seen_at=datetime.fromisoformat(last),
        missed_fetches=missed,
        status=status,
        requirements=None if requirements is None else json.loads(requirements),
        fit_score=score,
        fit_rationale=rationale,
        dispatched_hash=dispatched,
    )


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(value)
    except ValueError:
        return False
    return True


class DataApiPostingStore:
    """``PostingStore`` on Aurora, plus the two board methods ``shortlist seed-boards`` needs."""

    def __init__(self, api: DataApi) -> None:
        self.api = api

    def enabled_boards(self) -> list[BoardRow]:
        return [_board(row) for row in self.api.query(_ENABLED_BOARDS)]

    def all_boards(self) -> list[BoardRow]:
        """Every board, disabled ones included: what seeding compares the file with."""
        return [_board(row) for row in self.api.query(_ALL_BOARDS)]

    def board_postings(self, board_id: str) -> list[PostingRow]:
        if not _is_uuid(board_id):
            return []
        return [_posting(row) for row in self.api.query(_BOARD_POSTINGS, {"board_id": board_id})]

    def get_posting(self, posting_id: str) -> PostingRow | None:
        if not _is_uuid(posting_id):
            return None
        rows = self.api.query(_GET_POSTING, {"id": posting_id})
        return _posting(rows[0]) if rows else None

    def save_poll(self, record: PollRecord) -> None:
        board = record.board_id
        if not _is_uuid(board):
            raise MissingRowError(board)
        with self.api.transaction() as tx:
            board_values: dict[str, Value] = {
                "etag": record.etag,
                "polled_at": record.polled_at,
                "last_status": record.last_status,
                "failures": record.failures,
                "next_poll_after": record.next_poll_after,
                "board_id": board,
            }
            if self.api.updated(_SAVE_BOARD_POLL, board_values, tx) != 1:
                raise MissingRowError(board)
            stored = {row[0] for row in self.api.query(_LISTED_IDS, {"board_id": board}, tx)}
            unknown = sorted({*record.seen, *record.missed} - stored)
            if unknown:
                raise MissingRowError(f"{board}: {len(unknown)} posting(s) not stored")
            changed: list[dict[str, Value]] = [
                {
                    "id": posting_id(board, listed.external_id),
                    "board_id": board,
                    "external_id": listed.external_id,
                    "company": listed.company,
                    "title": listed.title,
                    "location": listed.location,
                    "apply_url": listed.apply_url,
                    "content_hash": listed.content_hash,
                    "first_seen_at": record.polled_at,
                    "last_seen_at": record.polled_at,
                }
                for listed in record.changed
            ]
            seen: list[dict[str, Value]] = [
                {"last_seen_at": record.polled_at, "board_id": board, "external_id": external}
                for external in record.seen
            ]
            missed: list[dict[str, Value]] = [
                {
                    "missed_fetches": misses,
                    "closes": misses >= CLOSE_AFTER_MISSES,
                    "board_id": board,
                    "external_id": external,
                }
                for external, misses in record.missed.items()
            ]
            for sql, rows in ((_UPSERT_POSTING, changed), (_SEEN, seen), (_MISSED, missed)):
                if rows:
                    self.api.batch(sql, rows, tx)

    def save_assessment(self, record: AssessmentRecord) -> bool:
        if not _is_uuid(record.posting_id):
            return False
        values: dict[str, Value] = {
            "requirements": record.requirements,
            "fit_score": record.fit_score,
            "fit_rationale": record.fit_rationale,
            "dispatched_hash": record.content_hash,
            "status": record.status,
            "id": record.posting_id,
            "assessed_hash": record.content_hash,
        }
        return self.api.updated(_SAVE_ASSESSMENT, values) == 1

    def mark_dispatched(self, posting_id: str, content_hash: str) -> bool:
        if not _is_uuid(posting_id):
            return False
        values: dict[str, Value] = {
            "dispatched_hash": content_hash,
            "id": posting_id,
            "assessed_hash": content_hash,
        }
        return self.api.updated(_MARK_DISPATCHED, values) == 1

    def put_back(self, posting_id: str, content_hash: str) -> bool:
        if not _is_uuid(posting_id):
            return False
        values: dict[str, Value] = {"id": posting_id, "assessed_hash": content_hash}
        return self.api.updated(_PUT_BACK, values) == 1

    def month_spend(self, month: date) -> int:
        rows = self.api.query(_MONTH_SPEND, {"month": month.isoformat()})
        return int(rows[0][0]) if rows else 0

    def add_spend(self, month: date, micros: int, at: datetime) -> int:
        if micros < 0:
            raise ValueError("spend cannot be negative")
        values: dict[str, Value] = {"month": month.isoformat(), "micros": micros, "at": at}
        [[total]] = self.api.query(_ADD_SPEND, values)
        return int(total)

    def apply_board_plan(self, plan: SeedPlan) -> None:
        """Write a seeding plan in one transaction: all of it, or none."""
        with self.api.transaction() as tx:
            for change in plan.changes:
                if change.action == "disable":
                    values: dict[str, Value] = {"ats": change.ats, "board_token": change.token}
                    self.api.execute(_DISABLE_BOARD, values, tx)
                else:
                    values = {
                        "id": change.board_id,
                        "company": change.company,
                        "ats": change.ats,
                        "board_token": change.token,
                    }
                    self.api.execute(_UPSERT_BOARD, values, tx)


def rds_data_client(region: str) -> RdsDataClient:
    import boto3  # type: ignore[import-untyped]
    from botocore.config import Config  # type: ignore[import-untyped]

    # Standard retries cover throttling and 5xx; the store itself waits out a paused cluster.
    config = Config(connect_timeout=10, read_timeout=60, retries={"mode": "standard"})
    client: RdsDataClient = boto3.client("rds-data", region_name=region, config=config)
    return client


def data_api_store(
    env: Mapping[str, str],
    client_factory: Callable[[str], RdsDataClient] = rds_data_client,
) -> DataApiPostingStore:
    """The store for the deployed Lambdas and the CLI, configured from the environment."""
    cluster, secret, database = (_required(env, name) for name in DATABASE_SETTINGS)
    region = env.get("AWS_REGION", "").strip() or DEFAULT_REGION
    api = DataApi(client_factory(region), cluster_arn=cluster, secret_arn=secret, database=database)
    return DataApiPostingStore(api)


def _required(env: Mapping[str, str], name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise StoreConfigurationError(f"the environment variable {name} is not set")
    return value
