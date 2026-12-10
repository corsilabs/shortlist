import { CfnOutput, CfnParameter, Duration, Stack, type StackProps } from "aws-cdk-lib";
import { CfnBudget } from "aws-cdk-lib/aws-budgets";
import {
  type IRole,
  OidcProviderNative,
  PolicyDocument,
  PolicyStatement,
  Role,
  WebIdentityPrincipal,
} from "aws-cdk-lib/aws-iam";
import type { Construct } from "constructs";

/** The host that issues GitHub Actions' identity tokens. */
export const GITHUB_OIDC_HOST = "token.actions.githubusercontent.com";

/** The roles `cdk bootstrap` creates. CDK's CLI assumes these to do the actual deploy. */
export const BOOTSTRAP_ROLE_KINDS = [
  "deploy",
  "file-publishing",
  "image-publishing",
  "lookup",
] as const;

export interface DeployAccessStackProps extends StackProps {
  /** GitHub organization or user that owns the repository. */
  readonly githubOwner: string;
  /** Repository whose workflows may deploy. */
  readonly githubRepo: string;
  /** GitHub environment a deploy job must run in. */
  readonly deployEnvironment: string;
  /** Qualifier used when the account was bootstrapped. */
  readonly bootstrapQualifier: string;
  /** Monthly budget for the whole account, in US dollars. */
  readonly monthlyBudgetUsd: number;
}

/**
 * Lets GitHub Actions deploy without any stored AWS key (D32).
 *
 * GitHub gives each workflow job a short-lived signed token that says which repository,
 * branch or environment it runs for. AWS trusts GitHub's signature through the OIDC
 * provider, and the deploy role accepts only a token for this repository's deploy
 * environment. The role can do one thing: assume the CDK bootstrap roles, which do the
 * deploy. The stack also holds the account's budget alarm.
 *
 * Deployed once by hand. Deleting it would cut off every later deploy, so termination
 * protection is on.
 */
export class DeployAccessStack extends Stack {
  /** The role GitHub Actions assumes. */
  public readonly deployRole: IRole;

  public constructor(scope: Construct, id: string, props: DeployAccessStackProps) {
    super(scope, id, {
      description: "Shortlist: GitHub OIDC trust, deploy role and budget alarm (D32)",
      terminationProtection: true,
      ...props,
    });

    const provider = new OidcProviderNative(this, "GitHubOidcProvider", {
      url: `https://${GITHUB_OIDC_HOST}`,
      clientIds: ["sts.amazonaws.com"],
    });

    const subject = `repo:${props.githubOwner}/${props.githubRepo}:environment:${props.deployEnvironment}`;

    const deployRole = new Role(this, "DeployRole", {
      roleName: "shortlist-github-deploy",
      description: `Assumed by GitHub Actions for ${subject}; may only assume the CDK bootstrap roles`,
      maxSessionDuration: Duration.hours(1),
      // StringEquals, never StringLike: a wildcard here would let other repositories,
      // branches or environments deploy. The tests fail if this is widened.
      assumedBy: new WebIdentityPrincipal(provider.oidcProviderArn, {
        StringEquals: {
          [`${GITHUB_OIDC_HOST}:aud`]: "sts.amazonaws.com",
          [`${GITHUB_OIDC_HOST}:sub`]: subject,
        },
      }),
      inlinePolicies: {
        AssumeCdkBootstrapRoles: new PolicyDocument({
          statements: [
            new PolicyStatement({
              sid: "AssumeCdkBootstrapRoles",
              // The CDK CLI tags its sessions, so it needs sts:TagSession as well.
              actions: ["sts:AssumeRole", "sts:TagSession"],
              resources: BOOTSTRAP_ROLE_KINDS.map(
                (kind) =>
                  `arn:${this.partition}:iam::${this.account}:role/` +
                  `cdk-${props.bootstrapQualifier}-${kind}-role-${this.account}-${this.region}`,
              ),
            }),
          ],
        }),
      },
    });
    this.deployRole = deployRole;

    // The email is a deploy-time parameter so it never appears in the repository.
    const alertEmail = new CfnParameter(this, "BudgetAlertEmail", {
      type: "String",
      description: "Where AWS Budgets sends cost alerts",
      allowedPattern: "^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$",
      constraintDescription: "must be an email address",
    });
    const subscribers = [{ subscriptionType: "EMAIL", address: alertEmail.valueAsString }];

    new CfnBudget(this, "MonthlyBudget", {
      budget: {
        budgetName: "shortlist-monthly",
        budgetType: "COST",
        timeUnit: "MONTHLY",
        budgetLimit: { amount: props.monthlyBudgetUsd, unit: "USD" },
      },
      notificationsWithSubscribers: [
        {
          // Spending has passed 80% of the budget.
          notification: {
            notificationType: "ACTUAL",
            comparisonOperator: "GREATER_THAN",
            threshold: 80,
            thresholdType: "PERCENTAGE",
          },
          subscribers,
        },
        {
          // AWS forecasts the month will end over budget.
          notification: {
            notificationType: "FORECASTED",
            comparisonOperator: "GREATER_THAN",
            threshold: 100,
            thresholdType: "PERCENTAGE",
          },
          subscribers,
        },
      ],
    });

    new CfnOutput(this, "DeployRoleArn", {
      description: "Set as the AWS_DEPLOY_ROLE_ARN repository variable on GitHub",
      value: this.deployRole.roleArn,
    });
  }
}
