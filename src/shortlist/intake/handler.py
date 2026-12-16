"""The two Lambda entry points of D37, built from environment variables.

- ``poll_handler``: run by EventBridge Scheduler. Polls the due boards, saves the
  changes and puts each new or edited posting on the scoring queue. It holds no
  model and no guardrail permission.
- ``scoring_handler``: run by the scoring queue. Screens and scores each posting
  and writes the result; failures go back to the queue.

The store, the scoring model and the scoring inputs (profile and fact sheet) are
passed in as factories, so tests run on fakes. The deployed handlers at the end
of this module use the AWS adapters: the Data API store (D36), Claude on Bedrock
(D35, D38) and the profile and fact sheet from the documents bucket.

Environment (``IntakeStack`` sets each function's own subset):

- ``DB_CLUSTER_ARN``, ``DB_SECRET_ARN`` and ``DB_NAME``: the database (both).
- ``SCORING_QUEUE_URL``: the queue the poll run sends postings to (poll).
- ``DOCUMENTS_BUCKET``: where the profile and fact sheet live (scoring).
- ``GUARDRAIL_ID`` and ``GUARDRAIL_VERSION``: the injection screen, a published
  version, never DRAFT (scoring).
- ``SCORING_MODEL_ID``: a ``global.`` or ``us.`` inference profile (scoring).
- ``MONTHLY_SPEND_LIMIT_USD``: the most screening and scoring may spend in a calendar
  month (both, D39). Required: without it, or for a model with no known price, the
  functions refuse to run.
- ``AWS_REGION``: set by Lambda; us-east-2 by default (D33).
"""

import json
import os
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Any

from shortlist.discovery.http import Fetcher, HostThrottle, UrllibFetcher
from shortlist.intake.daily import run_daily
from shortlist.intake.dataapi_store import data_api_store
from shortlist.intake.dispatch import (
    InlineDispatcher,
    QueueClient,
    QueueDispatcher,
    handle_scoring_records,
)
from shortlist.intake.spend import SpendLimit, limit_micros
from shortlist.intake.store import PostingStore
from shortlist.llm import LanguageModel
from shortlist.llm.bedrock import bedrock_scoring_model
from shortlist.scoring import ScoringProfile, s3_scoring_inputs
from shortlist.screening import GuardrailsScreen, PromptScreen

Environment = Mapping[str, str]
StoreFactory = Callable[[Environment], PostingStore]
ModelFactory = Callable[[Environment], LanguageModel]
InputsFactory = Callable[[Environment], tuple[ScoringProfile, str]]
"""The scoring profile and ``scoring_context(profile, sheet)``, read from S3 when deployed."""
Handler = Callable[[Mapping[str, Any], Any], dict[str, Any]]

DEFAULT_REGION = "us-east-2"


class ConfigurationError(Exception):
    """The function is missing a setting or an adapter. The message names which."""


def required(env: Environment, name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise ConfigurationError(f"the environment variable {name} is not set")
    return value


def sqs_client(env: Environment) -> QueueClient:
    import boto3  # type: ignore[import-untyped]

    client: QueueClient = boto3.client("sqs", region_name=env.get("AWS_REGION", DEFAULT_REGION))
    return client


def guardrail_screen(env: Environment) -> PromptScreen:
    import boto3

    client = boto3.client("bedrock-runtime", region_name=env.get("AWS_REGION", DEFAULT_REGION))
    return GuardrailsScreen(
        client,
        guardrail_id=required(env, "GUARDRAIL_ID"),
        version=required(env, "GUARDRAIL_VERSION"),
    )


def board_fetcher() -> Fetcher:
    """One throttle for the whole run, so requests to a host stay at least 1 s apart (D20)."""
    return UrllibFetcher(HostThrottle())


def time_left(context: Any) -> Callable[[], float] | None:
    remaining = getattr(context, "get_remaining_time_in_millis", None)
    if remaining is None:
        return None
    return lambda: float(remaining()) / 1000


def make_poll_handler(
    store_factory: StoreFactory,
    *,
    queue_factory: Callable[[Environment], QueueClient] = sqs_client,
    fetcher_factory: Callable[[], Fetcher] = board_fetcher,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    environ: Environment | None = None,
) -> Handler:
    def handler(event: Mapping[str, Any], context: Any) -> dict[str, Any]:
        env = os.environ if environ is None else environ
        queue_url = required(env, "SCORING_QUEUE_URL")
        monthly = monthly_limit_micros(env)
        store = store_factory(env)
        dispatcher = QueueDispatcher(
            queue_factory(env), queue_url, store, monthly_limit_micros=monthly, clock=clock
        )
        summary = run_daily(
            store, fetcher_factory(), dispatcher, clock(), time_left=time_left(context)
        )
        # One JSON line, which CloudWatch Logs Insights reads as fields.
        print(summary.log_line())
        return {"totals": summary.totals(), "errors": summary.errors()}

    return handler


def monthly_limit_micros(env: Environment) -> int:
    """``MONTHLY_SPEND_LIMIT_USD`` in micro-dollars (D39). Missing or invalid fails closed."""
    text = required(env, "MONTHLY_SPEND_LIMIT_USD")
    try:
        return limit_micros(float(text))
    except ValueError as error:
        if "positive" in str(error):
            raise ConfigurationError(str(error)) from None
        raise ConfigurationError("MONTHLY_SPEND_LIMIT_USD is not a number") from None


def spend_limit(env: Environment) -> SpendLimit:
    """The month's spend limit and the scoring model's prices (D39). Fails closed."""
    monthly = monthly_limit_micros(env)
    try:
        return SpendLimit.of(monthly / 1_000_000, required(env, "SCORING_MODEL_ID"))
    except ValueError as error:
        raise ConfigurationError(str(error)) from error


def make_scoring_handler(
    store_factory: StoreFactory,
    model_factory: ModelFactory,
    inputs_factory: InputsFactory,
    *,
    screen_factory: Callable[[Environment], PromptScreen] = guardrail_screen,
    limit_factory: Callable[[Environment], SpendLimit] = spend_limit,
    environ: Environment | None = None,
) -> Handler:
    def handler(event: Mapping[str, Any], context: Any) -> dict[str, Any]:
        env = os.environ if environ is None else environ
        # The limit first: no store, model or screen is touched without one.
        limit = limit_factory(env)
        store = store_factory(env)
        profile, scoring_context = inputs_factory(env)
        dispatcher = InlineDispatcher(
            store,
            screen_factory(env),
            model_factory(env),
            profile,
            scoring_context,
            limit=limit,
        )
        response, results = handle_scoring_records(event.get("Records", []), store, dispatcher)
        outcomes: dict[str, int] = {}
        for result in results:
            outcomes[result.outcome] = outcomes.get(result.outcome, 0) + 1
        line = {
            "event": "scoring_batch",
            "model_calls": dispatcher.usage.model_calls,
            "screen_calls": dispatcher.usage.screen_calls,
            "spent_micros": dispatcher.usage.spent_micros,
            **dict(sorted(outcomes.items())),
            "errors": [{"message": r.message_id, "error": r.error} for r in results if r.error],
        }
        print(json.dumps(line, sort_keys=True, separators=(",", ":")))
        return response

    return handler


poll_handler = make_poll_handler(data_api_store)
scoring_handler = make_scoring_handler(data_api_store, bedrock_scoring_model, s3_scoring_inputs)
