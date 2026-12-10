# infra

**Status:** not started.

AWS CDK app (TypeScript), us-east-2 (D33). Planned stacks, one per concern:

| Stack | Contents |
|---|---|
| `DataStack` | Aurora Serverless v2 (min 0 ACU, Data API), S3 buckets, KMS key |
| `WorkflowStack` | Step Functions state machine, service Lambdas, EventBridge schedules |
| `AgentStack` | AgentCore Runtime agent, Gateway and Cedar policy, Identity provider, Guardrail (Standard tier; set `tierConfig` on every update) |
| `EmailStack` | SES receipt rule, raw-mail bucket, triage Lambda |
| `WebStack` | Cognito user pool, API Gateway, Amplify hosting |
| `DeployAccessStack` | The GitHub OIDC identity provider and the deploy role that GitHub Actions assumes (D32). Deployed once by hand with the owner's go-ahead; everything after goes through the workflow |

Deploys run on GitHub Actions, not CDK Pipelines (D32): `cdk synth` and `cdk diff` on every pull request, `cdk deploy` on merge to `main`, with the eval suite between dev and prod.

See [docs/services.md](../docs/services.md) for per-service configuration and gotchas.
