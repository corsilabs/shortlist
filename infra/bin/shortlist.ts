#!/usr/bin/env node
/**
 * Entry point for the CDK app. `cdk synth`, `cdk diff` and `cdk deploy` run this file.
 *
 * The account comes from the caller's AWS credentials (CDK sets CDK_DEFAULT_ACCOUNT); CI
 * synthesizes with no credentials, and the template then refers to "this account".
 */
import { App, Validations } from "aws-cdk-lib";
import { AwsSolutionsChecks } from "cdk-nag";
import { config } from "../lib/config.js";
import { DataStack } from "../lib/data-stack.js";
import { BUDGET_NAME, DIFF_ROLE_NAME, DeployAccessStack } from "../lib/deploy-access-stack.js";
import { GuardrailStack } from "../lib/guardrail-stack.js";
import { IntakeStack } from "../lib/intake-stack.js";

const app = new App();
const account = process.env["CDK_DEFAULT_ACCOUNT"];
const env = account === undefined ? { region: config.region } : { account, region: config.region };

new DeployAccessStack(app, "DeployAccess", {
  stackName: "shortlist-deploy-access",
  env,
  githubOwner: config.github.owner,
  githubOwnerId: config.github.ownerId,
  githubRepo: config.github.repo,
  githubRepoId: config.github.repoId,
  deployEnvironment: config.deployEnvironment,
  bootstrapQualifier: config.bootstrapQualifier,
  monthlyBudgetUsd: config.monthlyBudgetUsd,
});

const guardrail = new GuardrailStack(app, "Guardrail", {
  stackName: "shortlist-guardrail",
  env,
  promptAttackStrength: config.promptAttackStrength,
});

const data = new DataStack(app, "Data", {
  stackName: "shortlist-data",
  env,
  databaseName: config.data.databaseName,
  availabilityZones: config.data.availabilityZones,
  maxCapacityAcu: config.data.maxCapacityAcu,
  diffRoleName: DIFF_ROLE_NAME,
  bootstrapQualifier: config.bootstrapQualifier,
});

new IntakeStack(app, "Intake", {
  stackName: "shortlist-intake",
  env,
  cluster: data.cluster,
  secretArn: data.secretArn,
  databaseName: config.data.databaseName,
  dataKey: data.key,
  documents: data.documents,
  guardrail: guardrail.guardrail,
  guardrailVersion: guardrail.version,
  scoringModelId: config.scoringModelId,
  scheduleEnabled: config.intakeScheduleEnabled,
  spendLimitUsd: config.scoringMonthlyLimitUsd,
  budgetName: BUDGET_NAME,
  shutoffUsd: config.budgetShutoffUsd,
  monthlyBudgetUsd: config.monthlyBudgetUsd,
});

// cdk-nag checks every stack against the AWS Solutions rules; a finding fails synth.
Validations.of(app).addPlugins(new AwsSolutionsChecks(app, { verbose: true }));
