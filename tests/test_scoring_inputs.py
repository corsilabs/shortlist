"""Loading the scoring profile and fact sheet from S3, with a fake S3 client."""

import io
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from botocore.exceptions import ClientError, NoCredentialsError  # type: ignore[import-untyped]

from shortlist.fact_sheet import load_fact_sheet
from shortlist.scoring import load_scoring_profile, scoring_context
from shortlist.scoring.inputs import (
    CACHE_SECONDS,
    FACT_SHEET_KEY,
    PROFILE_KEY,
    S3ScoringInputs,
    ScoringInputsError,
    read_scoring_inputs,
    s3_client,
)

ROOT = Path(__file__).resolve().parent.parent
PROFILE = ROOT / "evals" / "scoring" / "profile.yaml"
FACT_SHEET = ROOT / "data" / "fact_sheet.example.yaml"
BUCKET = "shortlist-documents"
ENV = {"DOCUMENTS_BUCKET": BUCKET}
NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


def client_error(code: str, status: int) -> ClientError:
    return ClientError(
        {"Error": {"Code": code, "Message": "m"}, "ResponseMetadata": {"HTTPStatusCode": status}},
        "GetObject",
    )


class Bucket:
    """A fake S3 client holding one bucket's objects; a value that is an error is raised."""

    def __init__(self, objects: dict[str, bytes | Exception] | None = None) -> None:
        self.objects: dict[str, bytes | Exception] = (
            objects
            if objects is not None
            else {PROFILE_KEY: PROFILE.read_bytes(), FACT_SHEET_KEY: FACT_SHEET.read_bytes()}
        )
        self.reads: list[tuple[str, str]] = []

    def get_object(self, **kwargs: Any) -> dict[str, Any]:
        self.reads.append((kwargs["Bucket"], kwargs["Key"]))
        found = self.objects.get(kwargs["Key"])
        if found is None:
            raise client_error("NoSuchKey", 404)
        if isinstance(found, Exception):
            raise found
        return {"Body": io.BytesIO(found)}


class Clock:
    def __init__(self, now: datetime = NOW) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def loader(bucket: Bucket, clock: Clock | None = None) -> S3ScoringInputs:
    return S3ScoringInputs(client_factory=lambda env: bucket, clock=clock or Clock())


def test_the_inputs_match_what_the_local_cli_builds_from_the_same_files() -> None:
    profile, context = read_scoring_inputs(Bucket(), BUCKET, as_of="2026-12")
    expected = load_scoring_profile(PROFILE)
    assert profile == expected
    assert context == scoring_context(expected, load_fact_sheet(FACT_SHEET), as_of="2026-12")


def test_the_loader_reads_both_keys_from_the_bucket_in_the_environment() -> None:
    bucket = Bucket()
    profile, context = loader(bucket)(ENV)
    assert bucket.reads == [(BUCKET, PROFILE_KEY), (BUCKET, FACT_SHEET_KEY)]
    assert (PROFILE_KEY, FACT_SHEET_KEY) == ("profile/profile.yaml", "fact-sheet/fact_sheet.yaml")
    # Years of experience are counted to the current month.
    expected = scoring_context(profile, load_fact_sheet(FACT_SHEET), as_of="2026-12")
    assert context == expected


@pytest.mark.parametrize("env", [{}, {"DOCUMENTS_BUCKET": " "}])
def test_the_bucket_must_be_set(env: dict[str, str]) -> None:
    with pytest.raises(ScoringInputsError, match="DOCUMENTS_BUCKET is not set"):
        loader(Bucket())(env)


@pytest.mark.parametrize("missing", [PROFILE_KEY, FACT_SHEET_KEY])
def test_a_missing_object_is_named(missing: str) -> None:
    bucket = Bucket()
    del bucket.objects[missing]
    with pytest.raises(ScoringInputsError, match=rf"s3://{BUCKET}/{missing} is missing"):
        loader(bucket)(ENV)


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (client_error("AccessDenied", 403), r"access to s3://.*/profile/profile.yaml was denied"),
        (client_error("NoSuchBucket", 404), rf"the bucket {BUCKET} does not exist"),
        (client_error("SlowDown", 503), r"cannot read s3://.*/profile/profile.yaml \(SlowDown\)"),
        (NoCredentialsError(), r"cannot read s3://.*\(NoCredentialsError\)"),
    ],
)
def test_other_read_failures_are_named(error: Exception, message: str) -> None:
    bucket = Bucket()
    bucket.objects[PROFILE_KEY] = error
    with pytest.raises(ScoringInputsError, match=message):
        loader(bucket)(ENV)


def test_text_that_is_not_utf8_is_refused() -> None:
    bucket = Bucket()
    bucket.objects[PROFILE_KEY] = b"\xff\xfe"
    with pytest.raises(ScoringInputsError, match=r"profile\.yaml is not UTF-8 text"):
        loader(bucket)(ENV)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (b"- a list\n", "expected a mapping at the top level"),
        (b"search: {}\n", "does not have the shape scoring needs"),
        (b"search: [\n", "cannot read"),
    ],
)
def test_the_profile_is_validated_as_the_cli_does(text: bytes, message: str) -> None:
    bucket = Bucket()
    bucket.objects[PROFILE_KEY] = text
    with pytest.raises(
        ScoringInputsError, match=rf"s3://{BUCKET}/profile/profile.yaml: .*{message}"
    ):
        loader(bucket)(ENV)


def test_the_fact_sheet_is_validated_and_issues_are_listed_by_code_not_text() -> None:
    bucket = Bucket()
    # A repeated key, which plain YAML would silently accept.
    bucket.objects[FACT_SHEET_KEY] = b"basics: {}\nbasics: {}\n"
    with pytest.raises(ScoringInputsError) as raised:
        loader(bucket)(ENV)
    message = str(raised.value)
    assert message.startswith(f"s3://{BUCKET}/fact-sheet/fact_sheet.yaml is invalid (1 issue")
    assert "[yaml] <root>" in message


def test_a_fact_sheet_that_fails_the_schema_is_refused() -> None:
    bucket = Bucket()
    bucket.objects[FACT_SHEET_KEY] = b"roles: []\n"
    with pytest.raises(ScoringInputsError, match=r"fact_sheet.yaml is invalid \(\d+ issue"):
        loader(bucket)(ENV)


def test_the_inputs_are_cached_per_container_for_a_few_minutes() -> None:
    bucket = Bucket()
    clock = Clock()
    load = loader(bucket, clock)
    first = load(ENV)
    clock.now += timedelta(seconds=CACHE_SECONDS - 1)
    assert load(ENV) == first
    assert len(bucket.reads) == 2
    clock.now += timedelta(seconds=2)
    load(ENV)
    assert len(bucket.reads) == 4


def test_a_new_month_or_bucket_is_read_again() -> None:
    bucket = Bucket()
    clock = Clock(datetime(2026, 12, 31, 23, 59, 59, tzinfo=UTC))
    load = loader(bucket, clock)
    december = load(ENV)
    clock.now += timedelta(seconds=2)
    january = load(ENV)
    assert len(bucket.reads) == 4
    assert december[1] != january[1]  # one more month of experience
    load({"DOCUMENTS_BUCKET": "another"})
    assert bucket.reads[-1] == ("another", FACT_SHEET_KEY)


def test_a_failed_read_is_not_cached() -> None:
    bucket = Bucket()
    del bucket.objects[PROFILE_KEY]
    load = loader(bucket)
    with pytest.raises(ScoringInputsError):
        load(ENV)
    bucket.objects[PROFILE_KEY] = PROFILE.read_bytes()
    assert load(ENV)[0] == load_scoring_profile(PROFILE)


def test_the_s3_client_is_made_once_per_container() -> None:
    made: list[Mapping[str, str]] = []

    def factory(env: Mapping[str, str]) -> Bucket:
        made.append(env)
        return Bucket()

    load = S3ScoringInputs(client_factory=factory, clock=Clock(), cache_seconds=0)
    load(ENV)
    load(ENV)
    assert len(made) == 1


def test_the_default_s3_client_is_in_the_functions_region(monkeypatch: pytest.MonkeyPatch) -> None:
    made: list[tuple[str, str]] = []
    monkeypatch.setattr(
        "boto3.client", lambda service, **kwargs: made.append((service, kwargs["region_name"]))
    )
    s3_client({})
    s3_client({"AWS_REGION": "us-west-2"})
    assert made == [("s3", "us-east-2"), ("s3", "us-west-2")]
