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
// GitHub's immutable subject format: owner and repository names, each with its numeric ID.
const EXPECTED_SUBJECT = "repo:corsilabs@245055430/shortlist@1491527764:environment:production";

function synth(): { stack: DeployAccessStack; template: Template } {
  const app = new App();
  const stack = new DeployAccessStack(app, "DeployAccess", {
    env: { account: ACCOUNT, region: config.region },
    githubOwner: config.github.owner,
    githubOwnerId: config.github.ownerId,
    githubRepo: config.github.repo,
    githubRepoId: config.github.repoId,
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
const PR_SUBJECT = "repo:corsilabs@245055430/shortlist@1491527764:pull_request";

function roleNamed(name: string): Json {
  const found = Object.values(template.findResources("AWS::IAM::Role")).filter(
    (r) => properties(r)["RoleName"] === name,
  );
  assert.equal(found.length, 1, `expected exactly one role named ${name}`);
  return properties(found[0] as Json);
}

const deployRole = roleNamed("shortlist-github-deploy");
const diffRole = roleNamed("shortlist-github-diff");

/** The only trust policy either role may have: GitHub's provider, STS audience, one subject. */
function githubTrust(subject: string): Json {
  const oidcLogicalId = Object.keys(template.findResources("AWS::IAM::OIDCProvider"))[0];
  return {
    Version: "2012-10-17",
    Statement: [
      {
        Effect: "Allow",
        Action: "sts:AssumeRoleWithWebIdentity",
        Principal: { Federated: { Ref: oidcLogicalId } },
        Condition: {
          StringEquals: {
            [`${GITHUB_OIDC_HOST}:aud`]: "sts.amazonaws.com",
            [`${GITHUB_OIDC_HOST}:sub`]: subject,
          },
        },
      },
    ],
  };
}

/** A policy allowing sts:AssumeRole and sts:TagSession on exactly these bootstrap roles. */
function mayAssume(sid: string, kinds: readonly string[]): Json[] {
  // CloudFormation fills in the partition ("aws") when it deploys.
  const arns = kinds.map((kind) => ({
    "Fn::Join": [
      "",
      [
        "arn:",
        { Ref: "AWS::Partition" },
        `:iam::${ACCOUNT}:role/cdk-hnb659fds-${kind}-role-${ACCOUNT}-us-east-2`,
      ],
    ],
  }));
  return [
    {
      PolicyName: sid,
      PolicyDocument: {
        Version: "2012-10-17",
        Statement: [
          {
            Sid: sid,
            Effect: "Allow",
            Action: ["sts:AssumeRole", "sts:TagSession"],
            // IAM writes a single resource as a string, several as a list.
            Resource: arns.length === 1 ? arns[0] : arns,
          },
        ],
      },
    },
  ];
}

describe("deploy role", () => {
  test("trusts only this repository's production environment, through GitHub's provider", () => {
    assert.deepEqual(deployRole["AssumeRolePolicyDocument"], githubTrust(EXPECTED_SUBJECT));
  });

  test("the configured subject matches the documented one", () => {
    assert.equal(
      `repo:${config.github.owner}@${String(config.github.ownerId)}/` +
        `${config.github.repo}@${String(config.github.repoId)}:environment:${config.deployEnvironment}`,
      EXPECTED_SUBJECT,
    );
  });

  test("may only assume the four CDK bootstrap roles in this account and region", () => {
    assert.deepEqual(
      deployRole["Policies"],
      mayAssume("AssumeCdkBootstrapRoles", [
        "deploy",
        "file-publishing",
        "image-publishing",
        "lookup",
      ]),
    );
  });
});

describe("diff role", () => {
  test("trusts only pull requests from this repository, through GitHub's provider", () => {
    assert.deepEqual(diffRole["AssumeRolePolicyDocument"], githubTrust(PR_SUBJECT));
  });

  test("may only assume the read-only CDK lookup role", () => {
    assert.deepEqual(diffRole["Policies"], mayAssume("AssumeCdkLookupRole", ["lookup"]));
  });
});

describe("both roles", () => {
  for (const [name, role] of [
    ["deploy", deployRole],
    ["diff", diffRole],
  ] as const) {
    test(`${name}: no wildcard subject and no pattern operator`, () => {
      const text = JSON.stringify(role["AssumeRolePolicyDocument"]);
      assert.ok(!text.includes("*"), "a wildcard would let other repos or branches in");
      assert.ok(!text.includes("StringLike"), "StringLike allows patterns; use StringEquals");
    });

    test(`${name}: no managed policies, sessions at most one hour`, () => {
      assert.equal(role["ManagedPolicyArns"], undefined);
      assert.equal(role["MaxSessionDuration"], 3600);
    });
  }

  test("are the only roles and policies in the stack", () => {
    template.resourceCountIs("AWS::IAM::Role", 2);
    template.resourceCountIs("AWS::IAM::Policy", 0);
    template.resourceCountIs("AWS::IAM::ManagedPolicy", 0);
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
      githubOwnerId: config.github.ownerId,
      githubRepo: config.github.repo,
      githubRepoId: config.github.repoId,
      deployEnvironment: config.deployEnvironment,
      bootstrapQualifier: config.bootstrapQualifier,
      monthlyBudgetUsd: config.monthlyBudgetUsd,
    });
    Validations.of(app).addPlugins(new AwsSolutionsChecks(app));
    assert.doesNotThrow(() => app.synth());
  });
});
