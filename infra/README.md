# infra

**Status:** `DeployAccessStack` is deployed to the Shortlist account in us-east-2.
`GuardrailStack` and `DataStack` are deployed. `IntakeStack` is written and tested, and deploys
when its pull request merges and the owner approves the run; its schedule ships disabled. The
other stacks are not started.

AWS CDK app (TypeScript), us-east-2 (D33). Planned stacks, one per concern:

| Stack               | Contents                                                                                                                                                                                                                              |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `DeployAccessStack` | The GitHub OIDC identity provider, the deploy role and the read-only diff role that GitHub Actions assumes (D32), and the account's budget alarm. First deployed by hand; every change since goes through the workflow. **Deployed.** |
| `GuardrailStack`    | The prompt-attack Guardrail every posting and inbound email passes (rule 7, D35): Standard tier, US guardrail profile, one published version. No standing cost; billed per check                                                      |
| `DataStack`         | Aurora Serverless v2 PostgreSQL (0–2 ACU, auto-pause, Data API) in an isolated VPC, the documents bucket, the data key, and the schema migrations (D36). About $1.50 a month idle                                                     |
| `IntakeStack`       | The 6-hourly board poll (EventBridge Scheduler, off until the handlers are wired), the SQS scoring queue and dead-letter queue, the poll and scoring Lambdas, two alarms and the `shortlist-alerts` topic (D37). Cents a month        |
| `WorkflowStack`     | Step Functions state machine, service Lambdas, EventBridge schedules                                                                                                                                                                  |
| `AgentStack`        | AgentCore Runtime agent, Gateway and Cedar policy, Identity provider, grounding Guardrail (Standard tier; set `tierConfig` on every update)                                                                                           |
| `EmailStack`        | SES receipt rule, raw-mail bucket, triage Lambda                                                                                                                                                                                      |
| `WebStack`          | Cognito user pool, API Gateway, Amplify hosting                                                                                                                                                                                       |

Deploys run on GitHub Actions, not CDK Pipelines (D32): `cdk synth` and `cdk diff` on every
pull request, `cdk deploy` on merge to `main`, with the eval suite between dev and prod.

## Layout

| Path                         | What it is                                                                       |
| ---------------------------- | -------------------------------------------------------------------------------- |
| `bin/shortlist.ts`           | Entry point: builds the app and turns on cdk-nag                                 |
| `lib/config.ts`              | Region, repository, deploy environment, budget. Each value cites its decision    |
| `lib/deploy-access-stack.ts` | `DeployAccessStack`                                                              |
| `lib/guardrail-stack.ts`     | `GuardrailStack`                                                                 |
| `lib/data-stack.ts`          | `DataStack`; its migration Lambda ships `src/shortlist/migrations`               |
| `lib/intake-stack.ts`        | `IntakeStack`                                                                    |
| `lib/intake-code.ts`         | The intake Lambdas' bundle: `shortlist`, the schemas and the locked packages     |
| `lambda/`                    | The intake Lambdas' package list, its hash-pinned lock, and the import scan      |
| `test/`                      | Template tests (`node:test` and `aws-cdk-lib/assertions`); no AWS account needed |
| `cdk.json`                   | How the CDK CLI runs the app, and CDK's recommended feature flags                |

## How the deploy access works

1. GitHub gives each workflow job a short-lived token, signed by GitHub, that names the
   repository and the environment the job runs in.
2. The OIDC provider tells AWS to trust GitHub's signature.
3. The deploy role accepts a token only if its subject is exactly
   `repo:corsilabs@245055430/shortlist@1491527764:environment:production` (GitHub's immutable
   format: each name carries its permanent numeric ID). The `production` environment requires the
   owner's approval and accepts only `main`, so a token for it proves both.
4. The role may do one thing: assume the four roles `cdk bootstrap` creates, which do the deploy.

No AWS key is stored anywhere. `test/deploy-access-stack.test.ts` pins the trust policy and
the permissions exactly; widening either fails CI.

## Deploying

Changes reach AWS only through a pull request:

1. **Pull request.** CI runs the infra checks (lint, types, tests, synth). The **Infra diff**
   workflow shows what would change in AWS, in its run summary, using the read-only role
   `shortlist-github-diff`.
2. **Merge to `main`.** If `infra/` changed, the **Deploy** workflow starts and waits in the
   `production` environment.
3. **Approve.** The owner approves the run on GitHub (Actions → the run → Review deployments).
   The job then assumes `shortlist-github-deploy` and runs `cdk deploy --all`.

Repository variables: `AWS_DIFF_ROLE_ARN` (repository) and `AWS_DEPLOY_ROLE_ARN` (on the
`production` environment). They are role addresses, not secrets.

## Working locally

Sign in through IAM Identity Center with the `shortlist` profile, which points at the
Shortlist account:

```bash
aws sso login --profile shortlist
cd infra && npm ci
npx cdk diff --profile shortlist
```

Deploy from a laptop only to recover from a broken pipeline; everything else goes through
the workflow.

## How it was set up (once, 2026-12-10)

- A member account `shortlist` in the owner's AWS Organization, with access through IAM
  Identity Center. Its root user has no password.
- `cdk bootstrap aws://ACCOUNT_ID/us-east-2 --termination-protection`
- `cdk deploy DeployAccess --parameters BudgetAlertEmail=...` (the email is stored only in the
  stack's parameters, never in the repository; later deploys reuse it)
- The `production` GitHub environment (required reviewer: the owner; branch: `main`) and the two
  repository variables.

Cost: the OIDC provider, roles and the first two budgets are free; the bootstrap bucket and
container repository cost cents a month while nearly empty.
