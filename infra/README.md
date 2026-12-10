# infra

**Status:** `DeployAccessStack` is written and tested, not yet deployed. The other stacks are
not started.

AWS CDK app (TypeScript), us-east-2 (D33). Planned stacks, one per concern:

| Stack               | Contents                                                                                                                                                                                            |
| ------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `DeployAccessStack` | The GitHub OIDC identity provider, the deploy role that GitHub Actions assumes (D32), and the account's budget alarm. Deployed once by hand; everything after goes through the workflow. **Built.** |
| `DataStack`         | Aurora Serverless v2 (min 0 ACU, Data API), S3 buckets, KMS key                                                                                                                                     |
| `WorkflowStack`     | Step Functions state machine, service Lambdas, EventBridge schedules                                                                                                                                |
| `AgentStack`        | AgentCore Runtime agent, Gateway and Cedar policy, Identity provider, Guardrail (Standard tier; set `tierConfig` on every update)                                                                   |
| `EmailStack`        | SES receipt rule, raw-mail bucket, triage Lambda                                                                                                                                                    |
| `WebStack`          | Cognito user pool, API Gateway, Amplify hosting                                                                                                                                                     |

Deploys run on GitHub Actions, not CDK Pipelines (D32): `cdk synth` and `cdk diff` on every
pull request, `cdk deploy` on merge to `main`, with the eval suite between dev and prod.

## Layout

| Path                         | What it is                                                                       |
| ---------------------------- | -------------------------------------------------------------------------------- |
| `bin/shortlist.ts`           | Entry point: builds the app and turns on cdk-nag                                 |
| `lib/config.ts`              | Region, repository, deploy environment, budget. Each value cites its decision    |
| `lib/deploy-access-stack.ts` | `DeployAccessStack`                                                              |
| `test/`                      | Template tests (`node:test` and `aws-cdk-lib/assertions`); no AWS account needed |
| `cdk.json`                   | How the CDK CLI runs the app, and CDK's recommended feature flags                |

## How the deploy access works

1. GitHub gives each workflow job a short-lived token, signed by GitHub, that names the
   repository and the environment the job runs in.
2. The OIDC provider tells AWS to trust GitHub's signature.
3. The deploy role accepts a token only if its subject is exactly
   `repo:corsilabs/shortlist:environment:production`. The `production` environment requires the
   owner's approval and accepts only `main`, so a token for it proves both.
4. The role may do one thing: assume the four roles `cdk bootstrap` creates, which do the deploy.

No AWS key is stored anywhere. `test/deploy-access-stack.test.ts` pins the trust policy and
the permissions exactly; widening either fails CI.

## First deploy (the owner, once)

Needs an AWS account for Shortlist alone (the budget covers the whole account, and an account
can hold only one GitHub OIDC provider) and an AWS CLI profile, here `shortlist`, signed in
through IAM Identity Center.

```bash
cd infra && npm ci
npx cdk bootstrap aws://ACCOUNT_ID/us-east-2 --profile shortlist
npx cdk deploy DeployAccess --profile shortlist --parameters BudgetAlertEmail=YOUR_EMAIL
```

The deploy prints `DeployRoleArn`. Cost: the OIDC provider and role are free, and the first
two AWS budgets are free. `cdk bootstrap` creates an S3 bucket and an ECR repository that
cost cents a month while nearly empty.
