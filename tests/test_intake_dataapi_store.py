"""What the Data API store does beyond the shared contract (``test_intake_store``).

Transactions, typed parameters, waiting out a paused cluster, batching, and the
factory that reads the Lambda's environment. The fake client runs the SQL on
SQLite and checks that every statement of an open transaction names it; nothing
here reaches AWS. The companies and postings are fictional.
"""

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from fake_rds_data import CLUSTER_ARN, DATABASE, SECRET_ARN, ClientError, FakeRdsData
from shortlist.discovery.http import FetchResult
from shortlist.intake import AssessmentRecord, QueueDispatcher, run_daily
from shortlist.intake import dataapi_store as module
from shortlist.intake.dataapi_store import (
    RESUME_DELAYS,
    DataApi,
    DataApiPostingStore,
    MissingRowError,
    StoreConfigurationError,
    data_api_store,
    error_code,
    field_value,
    parameter,
    rds_data_client,
)
from test_intake_store import BOARD, KEY, NOW, insert_board, listed, poll

FIXTURES = Path(__file__).parent / "fixtures" / "boards"
LEVER_URL = "https://api.lever.co/v0/postings/contoso?mode=json"


class Sleeps(list[float]):
    def __call__(self, seconds: float) -> None:
        self.append(seconds)


def make(fake: FakeRdsData | None = None) -> tuple[DataApiPostingStore, FakeRdsData, Sleeps]:
    fake = fake or FakeRdsData()
    insert_board(fake, BOARD)
    sleeps = Sleeps()
    api = DataApi(fake, CLUSTER_ARN, SECRET_ARN, DATABASE, sleep=sleeps)
    return DataApiPostingStore(api), fake, sleeps


def sql_constants() -> set[str]:
    names = vars(module).items()
    return {value for name, value in names if name.startswith("_") and isinstance(value, str)}


def test_a_poll_is_one_transaction_from_begin_to_commit() -> None:
    store, fake, _ = make()
    store.save_poll(poll(changed=(listed("j1"), listed("j2"))))
    store.save_poll(poll(seen=("j1",), missed={"j2": 1}))
    assert fake.calls == [
        "begin_transaction",
        "execute_statement",  # the board
        "execute_statement",  # the stored external IDs, to refuse unknown ones
        "batch_execute_statement",  # the changed postings
        "commit_transaction",
        "begin_transaction",
        "execute_statement",
        "execute_statement",
        "batch_execute_statement",  # seen
        "batch_execute_statement",  # missed
        "commit_transaction",
    ]
    assert fake.transaction is None


def test_a_failing_statement_rolls_the_whole_poll_back() -> None:
    store, fake, _ = make()
    store.save_poll(poll(changed=(listed("j1"),)))
    fake.fail_on = "missed_fetches = :missed_fetches"
    with pytest.raises(ClientError):
        store.save_poll(poll(etag="e2", changed=(listed("j2"),), missed={"j1": 1}))
    assert fake.calls[-1] == "rollback_transaction"
    assert fake.rows("select etag from company_boards") == [("e1",)]
    assert fake.rows("select external_id from postings") == [("j1",)]


def test_an_unknown_posting_is_refused_before_anything_is_written() -> None:
    store, fake, _ = make()
    with pytest.raises(MissingRowError, match="1 posting"):
        store.save_poll(poll(changed=(listed("j1"),), seen=("gone",)))
    assert "batch_execute_statement" not in fake.calls
    assert fake.calls[-1] == "rollback_transaction"
    assert fake.rows("select count(*) from postings") == [(0,)]


def test_a_failed_commit_is_reported_and_rolled_back() -> None:
    store, fake, _ = make()
    fake.fail_commit = True
    with pytest.raises(ClientError, match="commit failed"):
        store.save_poll(poll(changed=(listed(),)))
    assert fake.calls[-2:] == ["commit_transaction", "rollback_transaction"]
    assert fake.rows("select count(*) from postings") == [(0,)]


def test_a_large_poll_is_sent_in_batches() -> None:
    store, fake, _ = make()
    changed = tuple(listed(f"j{n:03d}") for n in range(module.BATCH_SIZE * 2 + 1))
    store.save_poll(poll(changed=changed))
    assert fake.calls.count("batch_execute_statement") == 3
    assert fake.rows("select count(*) from postings") == [(len(changed),)]


def test_reads_and_single_writes_hold_no_transaction() -> None:
    store, fake, _ = make()
    store.save_poll(poll(changed=(listed(),)))
    fake.calls.clear()
    store.enabled_boards()
    store.board_postings(BOARD.id)
    store.get_posting(KEY)
    store.mark_dispatched(KEY, "h1")
    store.put_back(KEY, "h1")
    store.month_spend(date(2026, 12, 1))
    # One statement, so two scoring Lambdas adding at once cannot lose a sum (D39).
    store.add_spend(date(2026, 12, 1), 5, NOW)
    assert fake.calls == ["execute_statement"] * 7
    assert fake.rows("select month, micros from monthly_spend") == [("2026-12-01", 5)]


def test_every_statement_is_fixed_text_and_values_travel_as_parameters() -> None:
    store, fake, _ = make()
    store.save_poll(poll(changed=(listed(title="Engineer'; drop table postings; --"),)))
    store.save_poll(poll(seen=("j1",), missed={}))
    store.save_poll(poll(missed={"j1": 2}))
    store.mark_dispatched(KEY, "h1")
    store.put_back(KEY, "h1")
    store.add_spend(date(2026, 12, 1), 5, NOW)
    store.month_spend(date(2026, 12, 1))
    store.enabled_boards()
    store.board_postings(BOARD.id)
    store.get_posting(KEY)
    record = AssessmentRecord(
        posting_id=KEY, content_hash="h1", status="open", requirements={"years": 3}
    )
    store.save_assessment(record)
    constants = sql_constants()
    assert {sql for sql, _ in fake.statements} <= constants
    assert store.get_posting(KEY) is not None
    titles = fake.rows("select title from postings")
    assert titles == [("Engineer'; drop table postings; --",)]


def test_timestamps_are_sent_in_utc_with_their_offset() -> None:
    eastern = timezone(timedelta(hours=-5))
    sent = parameter("at", datetime(2026, 12, 14, 7, 0, tzinfo=eastern))
    assert sent == {"name": "at", "value": {"stringValue": "2026-12-14T12:00:00+00:00"}}
    with pytest.raises(ValueError, match="time zone"):
        parameter("at", datetime(2026, 12, 14, 12, 0))


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, {"isNull": True}),
        (True, {"booleanValue": True}),
        (0, {"longValue": 0}),
        ("x", {"stringValue": "x"}),
        ({"b": [1], "a": "é"}, {"stringValue": '{"a":"é","b":[1]}'}),
    ],
)
def test_parameters_carry_their_type(value: Any, expected: dict[str, Any]) -> None:
    assert parameter("p", value) == {"name": "p", "value": expected}


def test_result_fields_are_read_by_type() -> None:
    assert field_value({"isNull": True}) is None
    assert field_value({"doubleValue": 1.5}) == 1.5
    assert field_value({"booleanValue": False}) is False
    with pytest.raises(ValueError, match="unexpected"):
        field_value({"arrayValue": {}})


def test_a_paused_cluster_is_waited_out() -> None:
    store, fake, sleeps = make()
    fake.resuming = 3
    assert [board.id for board in store.enabled_boards()] == [BOARD.id]
    assert sleeps == list(RESUME_DELAYS[:3])


def test_resuming_is_retried_inside_a_poll_too() -> None:
    store, fake, sleeps = make()
    fake.resuming = 2
    store.save_poll(poll(changed=(listed(),)))
    assert len(sleeps) == 2
    assert fake.rows("select count(*) from postings") == [(1,)]


def test_the_wait_is_bounded_and_longer_than_a_cold_resume() -> None:
    assert 30 <= sum(RESUME_DELAYS) <= 90
    store, fake, sleeps = make()
    fake.resuming = len(RESUME_DELAYS) + 5
    with pytest.raises(ClientError, match="DatabaseResumingException"):
        store.enabled_boards()
    assert sleeps == list(RESUME_DELAYS)


def test_other_errors_are_not_retried() -> None:
    store, fake, sleeps = make()
    fake.fail_on = "from company_boards"
    with pytest.raises(ClientError, match="BadRequestException"):
        store.enabled_boards()
    assert sleeps == []


def test_error_codes_are_read_only_from_aws_errors() -> None:
    assert error_code(ClientError("DatabaseUnavailableException")) == "DatabaseUnavailableException"
    assert error_code(ValueError("x")) is None
    odd = ValueError("x")
    odd.response = {"Error": {"Code": 7}}  # type: ignore[attr-defined]
    assert error_code(odd) is None


def test_the_daily_run_stores_and_dispatches_through_the_data_api() -> None:
    store, _, _ = make()
    body = (FIXTURES / "lever.json").read_bytes()
    requests: list[str] = []

    def fetch(url: str, etag: str | None) -> FetchResult:
        requests.append(url)
        return FetchResult(status=200, etag='W/"v1"', body=body)

    class Queue:
        sent = 0

        def send_message(self, **kwargs: Any) -> dict[str, Any]:
            Queue.sent += 1
            return {"MessageId": str(Queue.sent)}

    dispatcher = QueueDispatcher(Queue(), "https://sqs.example/queue", store)
    summary = run_daily(store, fetch, dispatcher, NOW)
    assert requests == [LEVER_URL]
    rows = store.board_postings(BOARD.id)
    assert rows
    assert Queue.sent == len(rows)
    assert not any(row.pending for row in rows)
    assert summary.errors() == []
    board = store.enabled_boards()[0]
    assert (board.etag, board.last_polled_at, board.last_status) == ('W/"v1"', NOW, 200)


def test_the_factory_reads_the_environment() -> None:
    regions: list[str] = []

    def client(region: str) -> FakeRdsData:
        regions.append(region)
        return FakeRdsData()

    env = {"DB_CLUSTER_ARN": CLUSTER_ARN, "DB_SECRET_ARN": SECRET_ARN, "DB_NAME": DATABASE}
    store = data_api_store(env, client)
    assert (store.api.cluster_arn, store.api.secret_arn, store.api.database) == (
        CLUSTER_ARN,
        SECRET_ARN,
        DATABASE,
    )
    data_api_store({**env, "AWS_REGION": "us-west-2"}, client)
    assert regions == ["us-east-2", "us-west-2"]


@pytest.mark.parametrize("name", ["DB_CLUSTER_ARN", "DB_SECRET_ARN", "DB_NAME"])
def test_the_factory_names_a_missing_setting(name: str) -> None:
    env = {"DB_CLUSTER_ARN": CLUSTER_ARN, "DB_SECRET_ARN": SECRET_ARN, "DB_NAME": DATABASE}
    with pytest.raises(StoreConfigurationError, match=name) as raised:
        data_api_store({**env, name: "  "}, lambda region: FakeRdsData())
    assert CLUSTER_ARN not in str(raised.value)


def test_the_real_client_is_built_without_calling_aws(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    client: Any = rds_data_client("us-east-2")
    assert client.meta.region_name == "us-east-2"
    assert client.meta.service_model.service_name == "rds-data"
    assert client.meta.config.read_timeout == 60


def test_naive_times_from_the_database_are_never_produced() -> None:
    store, _, _ = make()
    store.save_poll(poll(at=datetime(2026, 12, 14, 7, 0, tzinfo=timezone(timedelta(hours=-5)))))
    board = store.enabled_boards()[0]
    assert board.last_polled_at == NOW
    assert board.last_polled_at is not None
    assert board.last_polled_at.utcoffset() == timedelta(0)
