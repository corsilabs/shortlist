"""The CloudFormation custom resource that applies the migrations on every deploy (D36).

``DataStack`` points a custom resource at a Lambda whose handler is ``on_event``. The
resource's properties carry a hash of the migration files, so a deploy that adds one sends
an Update, and the Lambda applies it. If a migration fails, the resource fails and
CloudFormation rolls the deploy back.

Create and Update apply what is pending. Delete changes nothing: the database outlives the
stack (it is kept as a snapshot), so its tables are never dropped from here.

CloudFormation waits for a reply at the ``ResponseURL`` it sends, so every path, including
an error, ends with one. The reply's reason names the error but never holds a secret: the
Data API takes the secret's ARN, not its value.
"""

import json
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any

from shortlist.migrations.runner import DataApi, DataApiClient, load_migrations, migrate

PHYSICAL_ID = "shortlist-schema"
_REASON_LIMIT = 1_000

Send = Callable[[str, bytes], None]


def handle(event: Mapping[str, Any], client: DataApiClient, send: Send) -> dict[str, Any]:
    """Run one custom-resource request, reply to CloudFormation, and return the reply."""
    reply: dict[str, Any] = {
        "PhysicalResourceId": event.get("PhysicalResourceId", PHYSICAL_ID),
        "StackId": event["StackId"],
        "RequestId": event["RequestId"],
        "LogicalResourceId": event["LogicalResourceId"],
    }
    try:
        if event["RequestType"] == "Delete":
            data = {"Applied": "", "Unknown": ""}
        else:
            properties = event["ResourceProperties"]
            api = DataApi(
                client,
                cluster_arn=properties["ClusterArn"],
                secret_arn=properties["SecretArn"],
                database=properties["Database"],
            )
            result = migrate(api, load_migrations())
            data = {"Applied": ",".join(result.applied), "Unknown": ",".join(result.unknown)}
        reply.update(Status="SUCCESS", Data=data)
    except Exception as error:
        reason = f"{type(error).__name__}: {error}"[:_REASON_LIMIT]
        reply.update(Status="FAILED", Reason=reason)
    print(json.dumps({"RequestType": event.get("RequestType"), **reply}, sort_keys=True))
    send(event["ResponseURL"], json.dumps(reply, sort_keys=True).encode("utf-8"))
    return reply


def put_response(url: str, body: bytes) -> None:  # pragma: no cover - network
    """Reply to CloudFormation's presigned S3 URL. It requires an empty content type."""
    request = urllib.request.Request(
        url, data=body, method="PUT", headers={"Content-Type": "", "Content-Length": str(len(body))}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        response.read()


def on_event(event: Mapping[str, Any], _context: object) -> None:  # pragma: no cover - AWS
    """The Lambda entry point."""
    import boto3  # type: ignore[import-untyped]  # in the Lambda runtime; untyped

    handle(event, boto3.client("rds-data"), put_response)
