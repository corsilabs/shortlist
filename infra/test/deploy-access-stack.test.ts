/**
 * Tests for DeployAccessStack. They read the CloudFormation template CDK produces, so they
 * run offline, with no AWS account.
 *
 * The trust-policy tests are the important ones: the deploy role can change everything in
 * the account, so who may assume it is pinned exactly, and any widening fails here.
 */
import assert from "node:assert/strict";
import { describe, test } from "node:test";
import { App, Validations } from "aws-cdk-lib";
import { Match, Template } from "aws-cdk-lib/assertions";
import { AwsSolutionsChecks } from "cdk-nag";
import { config } from "../lib/config.js";
import { DeployAccessStack, GITHUB_OIDC_HOST } from "../lib/deploy-access-stack.js";

const ACCOUNT = "111111111111";
const EXPECTED_SUBJECT = "repo:corsilabs/shortlist:environment:production";

function synth(): { stack: DeployAccessStack; template: Template } {
  const app = new App();
  const stack = new DeployAccessStack(app, "DeployAccess", {
    env: { account: ACCOUNT, region: config.region },
    githubOwner: config.github.owner,
    githubRepo: config.github.repo,
    deployEnvironment: config.deployEnvironment,
    bootstrapQualifier: config.bootstrapQualifier,
    monthlyBudgetUsd: config.monthlyBudgetUsd,
  });
  return { stack, template: Template.fromStack(stack) };
}

type Json = Record<string, unknown>;

function onlyResource(template: Template, type: string): Json {
  const found = Object.values(template.findResources(type));
  assert.equal(found.length, 1, `expected exactly one ${type}`);
  return found[0] as Json;
}

function properties(resource: Json): Json {
  return resource["Properties"] as Json;
}

const { stack, template } = synth();
const role = properties(onlyResource(template, "AWS::IAM::Role"));

describe("deploy role trust policy", () => {
  test("trusts only this repository's production environment, through GitHub's provider", () => {
    const oidcLogicalId = Object.keys(template.findResources("AWS::IAM::OIDCProvider"))[0];
    assert.deepEqual(role["AssumeRolePolicyDocument"], {
      Version: "2012-10-17",
      Statement: [
        {
          Effect: "Allow",
          Action: "sts:AssumeRoleWithWebIdentity",
          Principal: { Federated: { Ref: oidcLogicalId } },
          Condition: {
            StringEquals: {
              [`${GITHUB_OIDC_HOST}:aud`]: "sts.amazonaws.com",
              [`${GITHUB_OIDC_HOST}:sub`]: EXPECTED_SUBJECT,
            },
          },
        },
      ],
    });
  });

  test("has no wildcard subject and no pattern operator", () => {
    const text = JSON.stringify(role["AssumeRolePolicyDocument"]);
    assert.ok(!text.includes("*"), "a wildcard would let other repos or branches deploy");
    assert.ok(!text.includes("StringLike"), "StringLike allows patterns; use StringEquals");
  });

  test("the configured subject matches the documented one", () => {
    assert.equal(
      `repo:${config.github.owner}/${config.github.repo}:environment:${config.deployEnvironment}`,
      EXPECTED_SUBJECT,
    );
  });
});

describe("deploy role permissions", () => {
  test("may only assume the four CDK bootstrap roles in this account and region", () => {
    // CloudFormation fills in the partition ("aws") when it deploys.
    const resolvedArns = ["deploy", "file-publishing", "image-publishing", "lookup"].map(
      (kind) => ({
        "Fn::Join": [
          "",
          [
            "arn:",
            { Ref: "AWS::Partition" },
            `:iam::${ACCOUNT}:role/cdk-hnb659fds-${kind}-role-${ACCOUNT}-us-east-2`,
          ],
        ],
      }),
    );
    assert.deepEqual(role["Policies"], [
      {
        PolicyName: "AssumeCdkBootstrapRoles",
        PolicyDocument: {
          Version: "2012-10-17",
          Statement: [
            {
              Sid: "AssumeCdkBootstrapRoles",
              Effect: "Allow",
              Action: ["sts:AssumeRole", "sts:TagSession"],
              Resource: resolvedArns,
            },
          ],
        },
      },
    ]);
  });

  test("has no managed policies and no separate policy resources", () => {
    assert.equal(role["ManagedPolicyArns"], undefined);
    template.resourceCountIs("AWS::IAM::Policy", 0);
    template.resourceCountIs("AWS::IAM::ManagedPolicy", 0);
    template.resourceCountIs("AWS::IAM::Role", 1);
  });

  test("sessions last at most one hour", () => {
    assert.equal(role["MaxSessionDuration"], 3600);
  });
});

describe("GitHub OIDC provider", () => {
  test("points at GitHub Actions and accepts only the STS audience", () => {
    template.hasResourceProperties("AWS::IAM::OIDCProvider", {
      Url: `https://${GITHUB_OIDC_HOST}`,
      ClientIdList: ["sts.amazonaws.com"],
    });
  });

  test("is created natively, without a custom-resource Lambda", () => {
    template.resourceCountIs("AWS::Lambda::Function", 0);
  });
});

describe("budget alarm", () => {
  test("alerts at 80% of actual and 100% of forecast spend of the monthly budget", () => {
    const subscriber = [{ SubscriptionType: "EMAIL", Address: { Ref: "BudgetAlertEmail" } }];
    template.hasResourceProperties("AWS::Budgets::Budget", {
      Budget: {
        BudgetType: "COST",
        TimeUnit: "MONTHLY",
        BudgetLimit: { Amount: config.monthlyBudgetUsd, Unit: "USD" },
      },
      NotificationsWithSubscribers: [
        {
          Notification: Match.objectLike({ NotificationType: "ACTUAL", Threshold: 80 }),
          Subscribers: subscriber,
        },
        {
          Notification: Match.objectLike({ NotificationType: "FORECASTED", Threshold: 100 }),
          Subscribers: subscriber,
        },
      ],
    });
  });

  test("takes the email at deploy time, so it is never in the repository", () => {
    template.hasParameter("BudgetAlertEmail", { Type: "String" });
    const budget = properties(onlyResource(template, "AWS::Budgets::Budget"));
    const addresses = JSON.stringify(budget["NotificationsWithSubscribers"]);
    assert.ok(!/[^\s"@]+@[^\s"@]+/.test(addresses), "no literal email address in the template");
  });
});

describe("stack", () => {
  test("deploys to us-east-2 (D33) with termination protection on", () => {
    assert.equal(stack.region, "us-east-2");
    assert.equal(stack.terminationProtection, true);
  });

  test("passes the cdk-nag AWS Solutions checks", () => {
    const app = new App();
    new DeployAccessStack(app, "Checked", {
      env: { account: ACCOUNT, region: config.region },
      githubOwner: config.github.owner,
      githubRepo: config.github.repo,
      deployEnvironment: config.deployEnvironment,
      bootstrapQualifier: config.bootstrapQualifier,
      monthlyBudgetUsd: config.monthlyBudgetUsd,
    });
    Validations.of(app).addPlugins(new AwsSolutionsChecks(app));
    assert.doesNotThrow(() => app.synth());
  });
});
