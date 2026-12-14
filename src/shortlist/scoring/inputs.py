"""The scorer's inputs in AWS: the profile and the fact sheet, read from the documents bucket.

The deployed scorer reads the same two files the local CLI reads, from the S3
keys in ``docs/data-model.md``, and validates them with the same code: the
profile through ``scoring_profile_from_text`` and the fact sheet through
``fact_sheet_from_text``. So a file that ``shortlist score`` refuses, the Lambda
refuses too, and the scoring context it builds is byte-identical, which keeps
the model's prompt cache warm across both.

Errors name the bucket and key. Fact sheet problems are listed by issue code and
path only: an issue's message can quote the owner's text, and these errors end
up in CloudWatch Logs.

A Lambda container reuses what it read for a few minutes, so a batch of postings
costs two S3 reads, not two per posting, and an upload is picked up soon after.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from shortlist.errors import FactSheetError
from shortlist.fact_sheet import fact_sheet_from_text
from shortlist.scoring.profile import ProfileError, ScoringProfile, scoring_profile_from_text
from shortlist.scoring.prompt import scoring_context

PROFILE_KEY = "profile/profile.yaml"
FACT_SHEET_KEY = "fact-sheet/fact_sheet.yaml"
BUCKET_VARIABLE = "DOCUMENTS_BUCKET"
DEFAULT_REGION = "us-east-2"  # D33
CACHE_SECONDS = 300
_LISTED_ISSUES = 10

Environment = Mapping[str, str]


class ScoringInputsError(Exception):
    """The profile or fact sheet could not be loaded. The message names which, and why."""


class ObjectClient(Protocol):
    def get_object(self, **kwargs: Any) -> Mapping[str, Any]: ...


def s3_client(env: Environment) -> ObjectClient:
    import boto3  # type: ignore[import-untyped]

    client: ObjectClient = boto3.client("s3", region_name=env.get("AWS_REGION", DEFAULT_REGION))
    return client


def read_scoring_inputs(
    client: ObjectClient, bucket: str, as_of: str
) -> tuple[ScoringProfile, str]:
    """The scoring profile and ``scoring_context(profile, sheet, as_of)`` from ``bucket``."""
    profile_uri = _uri(bucket, PROFILE_KEY)
    try:
        profile = scoring_profile_from_text(
            _read_text(client, bucket, PROFILE_KEY), source=profile_uri
        )
    except ProfileError as error:
        message = str(error)
        if not message.startswith(profile_uri):
            message = f"{profile_uri}: {message}"
        raise ScoringInputsError(message) from error

    sheet_uri = _uri(bucket, FACT_SHEET_KEY)
    try:
        sheet = fact_sheet_from_text(_read_text(client, bucket, FACT_SHEET_KEY))
    except FactSheetError as error:
        listed = "; ".join(
            f"[{issue.code}] {issue.path or '<root>'}" for issue in error.issues[:_LISTED_ISSUES]
        )
        more = len(error.issues) - _LISTED_ISSUES
        suffix = f"; and {more} more" if more > 0 else ""
        raise ScoringInputsError(
            f"{sheet_uri} is invalid ({len(error.issues)} issue(s)): {listed}{suffix}; "
            "run `shortlist check-fact-sheet` on the file for details"
        ) from error
    return profile, scoring_context(profile, sheet, as_of=as_of)


def _uri(bucket: str, key: str) -> str:
    return f"s3://{bucket}/{key}"


def _read_text(client: ObjectClient, bucket: str, key: str) -> str:
    uri = _uri(bucket, key)
    try:
        body: bytes = client.get_object(Bucket=bucket, Key=key)["Body"].read()
    # The AWS SDK raises its own error classes, which this module does not import.
    except Exception as error:
        raise _read_error(error, bucket, uri) from error
    try:
        return body.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ScoringInputsError(f"{uri} is not UTF-8 text") from error


def _read_error(error: Exception, bucket: str, uri: str) -> ScoringInputsError:
    details = getattr(error, "response", None)
    code = ""
    if isinstance(details, Mapping):
        code = str((details.get("Error") or {}).get("Code") or "")
    if code in {"NoSuchKey", "404", "NotFound"}:
        return ScoringInputsError(f"{uri} is missing ({code}); upload it to the documents bucket")
    if code == "NoSuchBucket":
        return ScoringInputsError(f"the bucket {bucket} does not exist (NoSuchBucket)")
    if code in {"AccessDenied", "403"}:
        return ScoringInputsError(
            f"access to {uri} was denied ({code}): the role needs s3:GetObject on it and "
            "kms:Decrypt on the bucket's key; without s3:ListBucket, S3 also answers this "
            "way for a key that does not exist"
        )
    return ScoringInputsError(f"cannot read {uri} ({code or type(error).__name__})")


@dataclass
class _Cached:
    key: tuple[str, str]
    loaded_at: datetime
    inputs: tuple[ScoringProfile, str]


class S3ScoringInputs:
    """``InputsFactory`` for the scoring Lambda: reads ``DOCUMENTS_BUCKET`` from the environment.

    The result is reused for ``cache_seconds`` within one container, and read
    again when the bucket or the month (which years of experience count to) changes.
    """

    def __init__(
        self,
        client_factory: Callable[[Environment], ObjectClient] = s3_client,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        cache_seconds: int = CACHE_SECONDS,
    ) -> None:
        self._client_factory = client_factory
        self._clock = clock
        self._ttl = timedelta(seconds=cache_seconds)
        self._client: ObjectClient | None = None
        self._cached: _Cached | None = None

    def __call__(self, env: Environment) -> tuple[ScoringProfile, str]:
        bucket = env.get(BUCKET_VARIABLE, "").strip()
        if not bucket:
            raise ScoringInputsError(f"the environment variable {BUCKET_VARIABLE} is not set")
        now = self._clock()
        key = (bucket, now.astimezone(UTC).strftime("%Y-%m"))
        cached = self._cached
        if cached is not None and cached.key == key and now - cached.loaded_at < self._ttl:
            return cached.inputs
        if self._client is None:
            self._client = self._client_factory(env)
        inputs = read_scoring_inputs(self._client, bucket, as_of=key[1])
        self._cached = _Cached(key, now, inputs)
        return inputs


s3_scoring_inputs = S3ScoringInputs()
"""The scoring Lambda's ``InputsFactory``: one per container, so the cache lives as long."""
