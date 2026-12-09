# infra

**Status:** not started.

AWS CDK app (TypeScript), us-east-1. Planned stacks, one per concern:

| Stack | Contents |
|---|---|
| `DataStack` | Aurora Serverless v2 (min 0 ACU, Data API), S3 buckets, KMS key |
| `WorkflowStack` | Step Functions state machine, service Lambdas, EventBridge schedules |
| `AgentStack` | AgentCore Runtime agent, Gateway and Cedar policy, Identity provider, Guardrail (Standard tier; set `tierConfig` on every update) |
| `EmailStack` | SES receipt rule, raw-mail bucket, triage Lambda |
| `WebStack` | Cognito user pool, API Gateway, Amplify hosting |
| `PipelineStack` | CDK Pipelines with a CodeBuild step that runs `evals/` and blocks on failure |

See [docs/services.md](../docs/services.md) for per-service configuration and gotchas.
