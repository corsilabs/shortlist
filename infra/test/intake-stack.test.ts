/**
 * Tests for IntakeStack. They read the synthesized template, so they run offline; asset
 * bundling (pip) is switched off here and runs in `npm run synth`.
 *
 * Every role's policy is pinned exactly: the poll has no Bedrock or S3 permission, and the
 * scorer may call only the guardrail and the one Haiku 5.5 `global.` profile, in the
 * three-part form AWS documents for global cross-Region inference. The D37 queue and
 * schedule settings, and the Lambda bundle's inputs, are pinned too.
 */
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { cpSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, test } from "node:test";
import { App, Duration, type IResolvable, Stack, Validations } from "aws-cdk-lib";
import { Match, Template } from "aws-cdk-lib/assertions";
import { AwsSolutionsChecks } from "cdk-nag";
import { config } from "../lib/config.js";
import { DataStack } from "../lib/data-stack.js";
import { BUDGET_NAME, DIFF_ROLE_NAME } from "../lib/deploy-access-stack.js";
import { GuardrailStack } from "../lib/guardrail-stack.js";
import {
  intakeCodeHash,
  LAMBDA_REQUIREMENTS,
  LAMBDA_REQUIREMENTS_DIR,
  PYTHON_SOURCE,
  SCHEMA_SOURCE,
} from "../lib/intake-code.js";
import { DATA_API_ACTIONS, INTAKE, IntakeStack, SHUTOFF_ACTIONS } from "../lib/intake-stack.js";

const ACCOUNT = "111111111111";
const REGION = config.region;
const CONTEXT = {
  ...(
    JSON.parse(readFileSync(new URL("../cdk.json", import.meta.url), "utf-8")) as {
      context: Record<string, unknown>;
    }
  ).context,
  // No pip during tests; `npm run synth` bundles for real.
  "aws:cdk:bundling-stacks": [],
};

type Json = Record<string, unknown>;

function build(app: App, scheduleEnabled: boolean = config.intakeScheduleEnabled) {
  const env = { account: ACCOUNT, region: REGION };
  const guardrail = new GuardrailStack(app, "Guardrail", {
    env,
    promptAttackStrength: config.promptAttackStrength,
  });
  const data = new DataStack(app, "Data", {
    env,
    databaseName: config.data.databaseName,
    availabilityZones: config.data.availabilityZones,
    maxCapacityAcu: config.data.maxCapacityAcu,
    diffRoleName: DIFF_ROLE_NAME,
    bootstrapQualifier: config.bootstrapQualifier,
  });
  const intake = new IntakeStack(app, "Intake", {
    env,
    cluster: data.cluster,
    secretArn: data.secretArn,
    databaseName: config.data.databaseName,
    dataKey: data.key,
    documents: data.documents,
    guardrail: guardrail.guardrail,
    guardrailVersion: guardrail.version,
    scoringModelId: config.scoringModelId,
    scheduleEnabled,
    spendLimitUsd: config.scoringMonthlyLimitUsd,
    budgetName: BUDGET_NAME,
    shutoffUsd: config.budgetShutoffUsd,
    monthlyBudgetUsd: config.monthlyBudgetUsd,
  });
  return { guardrail, data, intake };
}

const app = new App({ context: CONTEXT });
const { guardrail, data, intake } = build(app);
const template = Template.fromStack(intake);
/** A value from another stack, as the Intake template refers to it. */
const ref = (value: string | IResolvable): unknown => intake.resolve(value);

function only(type: string): { id: string; props: Json } {
  const found = Object.entries(template.findResources(type));
  assert.equal(found.length, 1, `expected exactly one ${type}`);
  const [id, resource] = found[0] as [string, Json];
  return { id, props: resource["Properties"] as Json };
}

function find(type: string, properties: Json): { id: string; props: Json } {
  const found = Object.entries(template.findResources(type, { Properties: properties }));
  assert.equal(found.length, 1, `expected exactly one matching ${type}`);
  const [id, resource] = found[0] as [string, Json];
  return { id, props: resource["Properties"] as Json };
}

const poll = find("AWS::Lambda::Function", { Handler: "shortlist.intake.handler.poll_handler" });
const scoring = find("AWS::Lambda::Function", {
  Handler: "shortlist.intake.handler.scoring_handler",
});
const queue = find("AWS::SQS::Queue", { VisibilityTimeout: Match.anyValue() });
const deadLetters = find("AWS::SQS::Queue", { MessageRetentionPeriod: Match.anyValue() });

/** The statements of the one policy attached to a role. */
function statements(roleId: string): Json[] {
  const policies = Object.values(template.findResources("AWS::IAM::Policy")).filter((p) =>
    JSON.stringify(p["Properties"]).includes(`{"Ref":"${roleId}"}`),
  );
  assert.equal(policies.length, 1, `expected one policy on ${roleId}`);
  const props = (policies[0] as Json)["Properties"] as Json;
  return (props["PolicyDocument"] as Json)["Statement"] as Json[];
}

function roleOf(fn: { props: Json }): string {
  return ((fn.props["Role"] as Json)["Fn::GetAtt"] as string[])[0] as string;
}

function logsStatement(fn: { props: Json }): Json {
  const logGroupId = ((fn.props["LoggingConfig"] as Json)["LogGroup"] as Json)["Ref"];
  return {
    Sid: "WriteOwnLogs",
    Effect: "Allow",
    Action: ["logs:CreateLogStream", "logs:PutLogEvents"],
    Resource: { "Fn::Join": ["", [{ "Fn::GetAtt": [logGroupId, "Arn"] }, ":*"]] },
  };
}

const databaseStatements = (): Json[] => [
  {
    Sid: "UseDataApi",
    Effect: "Allow",
    Action: [...DATA_API_ACTIONS],
    Resource: ref(data.cluster.clusterArn),
  },
  {
    Sid: "ReadDatabaseSecret",
    Effect: "Allow",
    Action: "secretsmanager:GetSecretValue",
    Resource: ref(data.secretArn),
  },
  {
    Sid: "DecryptWithDataKey",
    Effect: "Allow",
    Action: "kms:Decrypt",
    Resource: ref(data.key.keyArn),
  },
];

const PROFILE_ARN = `arn:aws:bedrock:us-east-2:${ACCOUNT}:inference-profile/global.anthropic.claude-sonnet-4-6`;

describe("config", () => {
  test("the schedule ships disabled, and the scorer uses the global Sonnet 4.6 profile", () => {
    assert.equal(config.intakeScheduleEnabled, false);
    assert.equal(config.scoringModelId, "global.anthropic.claude-sonnet-4-6");
  });

  /** Another IntakeStack with some props changed, to check what the constructor refuses. */
  function other(changes: Partial<ConstructorParameters<typeof IntakeStack>[2]>): () => void {
    const app2 = new App({ context: CONTEXT });
    const built = build(app2);
    return () =>
      new IntakeStack(app2, "Other", {
        env: { account: ACCOUNT, region: REGION },
        cluster: built.data.cluster,
        secretArn: built.data.secretArn,
        databaseName: config.data.databaseName,
        dataKey: built.data.key,
        documents: built.data.documents,
        guardrail: built.guardrail.guardrail,
        guardrailVersion: built.guardrail.version,
        scoringModelId: config.scoringModelId,
        scheduleEnabled: false,
        spendLimitUsd: config.scoringMonthlyLimitUsd,
        budgetName: BUDGET_NAME,
        shutoffUsd: config.budgetShutoffUsd,
        monthlyBudgetUsd: config.monthlyBudgetUsd,
        ...changes,
      });
  }

  test("the limits sit in order under the $50 budget (D39)", () => {
    assert.deepEqual(
      [config.scoringMonthlyLimitUsd, config.budgetShutoffUsd, config.monthlyBudgetUsd],
      [35, 45, 50],
    );
    for (const changes of [
      { spendLimitUsd: 0 },
      { spendLimitUsd: 45 },
      { shutoffUsd: 50 },
      { spendLimitUsd: Number.NaN },
    ]) {
      assert.throws(other(changes), /spendLimitUsd < shutoffUsd/, JSON.stringify(changes));
    }
  });

  test("a model ID that is not a global. profile is refused", () => {
    assert.throws(other({ scoringModelId: "us.anthropic.claude-haiku-5-5" }), /global\./);
  });
});

describe("schedule", () => {
  const schedule = only("AWS::Scheduler::Schedule");

  test("polls every 6 hours within a 30-minute window, and is off by default", () => {
    assert.equal(schedule.props["ScheduleExpression"], "rate(6 hours)");
    assert.deepEqual(schedule.props["FlexibleTimeWindow"], {
      Mode: "FLEXIBLE",
      MaximumWindowInMinutes: 30,
    });
    assert.equal(schedule.props["State"], "DISABLED");
  });

  test("turns on from config", () => {
    const enabled = Template.fromStack(build(new App({ context: CONTEXT }), true).intake);
    enabled.hasResourceProperties("AWS::Scheduler::Schedule", { State: "ENABLED" });
  });

  test("targets the poll Lambda with a retry policy and its own role", () => {
    const role = find("AWS::IAM::Role", {
      Description: "Lets EventBridge Scheduler start the intake poll",
    });
    assert.deepEqual(schedule.props["Target"], {
      Arn: { "Fn::GetAtt": [poll.id, "Arn"] },
      RoleArn: { "Fn::GetAtt": [role.id, "Arn"] },
      RetryPolicy: { MaximumRetryAttempts: 3, MaximumEventAgeInSeconds: 3600 },
    });
  });

  test("the schedule's role trusts only this account's default schedule group and may only start the poll", () => {
    const role = find("AWS::IAM::Role", {
      Description: "Lets EventBridge Scheduler start the intake poll",
    });
    assert.deepEqual(role.props["AssumeRolePolicyDocument"], {
      Version: "2012-10-17",
      Statement: [
        {
          Action: "sts:AssumeRole",
          Effect: "Allow",
          Principal: { Service: "scheduler.amazonaws.com" },
          Condition: {
            StringEquals: {
              "aws:SourceAccount": ACCOUNT,
              // Scheduler checks the schedule GROUP's ARN; a schedule's own ARN fails the
              // create with "must allow AWS EventBridge Scheduler to assume the role".
              "aws:SourceArn": `arn:aws:scheduler:us-east-2:${ACCOUNT}:schedule-group/default`,
            },
          },
        },
      ],
    });
    assert.deepEqual(statements(role.id), [
      {
        Sid: "StartPoll",
        Effect: "Allow",
        Action: "lambda:InvokeFunction",
        Resource: { "Fn::GetAtt": [poll.id, "Arn"] },
      },
    ]);
  });
});

describe("queues", () => {
  test("the scoring queue has D37's settings", () => {
    assert.equal(INTAKE.visibilityTimeout.toSeconds(), 6 * INTAKE.scoringTimeout.toSeconds());
    assert.deepEqual(queue.props, {
      SqsManagedSseEnabled: true,
      VisibilityTimeout: 1080,
      RedrivePolicy: {
        deadLetterTargetArn: { "Fn::GetAtt": [deadLetters.id, "Arn"] },
        maxReceiveCount: 3,
      },
    });
  });

  test("the dead-letter queue is encrypted and keeps messages 14 days", () => {
    assert.deepEqual(deadLetters.props, {
      SqsManagedSseEnabled: true,
      MessageRetentionPeriod: Duration.days(14).toSeconds(),
    });
  });

  test("both queues refuse requests without TLS", () => {
    for (const id of [queue.id, deadLetters.id]) {
      template.hasResourceProperties("AWS::SQS::QueuePolicy", {
        Queues: [{ Ref: id }],
        PolicyDocument: {
          Statement: [
            Match.objectLike({
              Effect: "Deny",
              Condition: { Bool: { "aws:SecureTransport": "false" } },
            }),
          ],
        },
      });
    }
  });

  test("the scorer reads one message at a time, at most two at once", () => {
    const mapping = only("AWS::Lambda::EventSourceMapping");
    assert.deepEqual(mapping.props, {
      BatchSize: 1,
      EventSourceArn: { "Fn::GetAtt": [queue.id, "Arn"] },
      FunctionName: { Ref: scoring.id },
      FunctionResponseTypes: ["ReportBatchItemFailures"],
      ScalingConfig: { MaximumConcurrency: 2 },
    });
  });
});

describe("Lambdas", () => {
  test("are Python 3.12 on arm64, with their own log groups kept a year", () => {
    for (const fn of [poll, scoring]) {
      assert.equal(fn.props["Runtime"], "python3.12");
      assert.deepEqual(fn.props["Architectures"], ["arm64"]);
      assert.equal(fn.props["MemorySize"], 512);
      assert.equal(fn.props["VpcConfig"], undefined);
    }
    const groups = Object.values(template.findResources("AWS::Logs::LogGroup"));
    assert.equal(groups.length, 2);
    for (const group of groups) {
      assert.equal((group["Properties"] as Json)["RetentionInDays"], 365);
    }
  });

  test("the poll may run 15 minutes, and Lambda does not retry it", () => {
    assert.equal(poll.props["Timeout"], 900);
    const config = only("AWS::Lambda::EventInvokeConfig");
    assert.deepEqual(config.props["FunctionName"], { Ref: poll.id });
    assert.equal(config.props["MaximumRetryAttempts"], 0);
  });

  test("neither reserves concurrency (the account's limit of 10 allows none)", () => {
    assert.equal(poll.props["ReservedConcurrentExecutions"], undefined);
    assert.equal(scoring.props["ReservedConcurrentExecutions"], undefined);
  });

  test("the scorer's timeout covers a 55-second database resume plus scoring", () => {
    assert.equal(scoring.props["Timeout"], 180);
  });

  test("the poll gets the database and the queue, nothing else", () => {
    assert.deepEqual(poll.props["Environment"], {
      Variables: {
        DB_CLUSTER_ARN: ref(data.cluster.clusterArn),
        DB_SECRET_ARN: ref(data.secretArn),
        DB_NAME: "shortlist",
        MONTHLY_SPEND_LIMIT_USD: "35",
        SCORING_QUEUE_URL: { Ref: queue.id },
      },
    });
  });

  test("the scorer gets the database, the documents bucket, the guardrail and the model", () => {
    assert.deepEqual(scoring.props["Environment"], {
      Variables: {
        DB_CLUSTER_ARN: ref(data.cluster.clusterArn),
        DB_SECRET_ARN: ref(data.secretArn),
        DB_NAME: "shortlist",
        DOCUMENTS_BUCKET: ref(data.documents.bucketName),
        GUARDRAIL_ID: ref(guardrail.guardrail.attrGuardrailId),
        GUARDRAIL_VERSION: ref(guardrail.version.attrVersion),
        SCORING_MODEL_ID: "global.anthropic.claude-sonnet-4-6",
        MONTHLY_SPEND_LIMIT_USD: "35",
      },
    });
  });
});

describe("permissions", () => {
  test("four roles, each with one inline policy and no managed policy", () => {
    const roles = Object.values(template.findResources("AWS::IAM::Role"));
    assert.equal(roles.length, 4);
    for (const role of roles) {
      assert.equal((role["Properties"] as Json)["ManagedPolicyArns"], undefined);
    }
    template.resourceCountIs("AWS::IAM::Policy", 4);
  });

  test("the poll may use the database, decrypt its secret and send to the queue", () => {
    assert.deepEqual(statements(roleOf(poll)), [
      logsStatement(poll),
      ...databaseStatements(),
      {
        Sid: "SendToScoringQueue",
        Effect: "Allow",
        Action: "sqs:SendMessage",
        Resource: { "Fn::GetAtt": [queue.id, "Arn"] },
      },
    ]);
  });

  test("the scorer may also read two documents, screen, and call one model profile", () => {
    const bucketArn = ref(data.documents.bucketArn);
    assert.deepEqual(statements(roleOf(scoring)), [
      logsStatement(scoring),
      ...databaseStatements(),
      {
        Sid: "ConsumeScoringQueue",
        Effect: "Allow",
        Action: [
          "sqs:ChangeMessageVisibility",
          "sqs:DeleteMessage",
          "sqs:GetQueueAttributes",
          "sqs:ReceiveMessage",
        ],
        Resource: { "Fn::GetAtt": [queue.id, "Arn"] },
      },
      {
        Sid: "ReadScoringInputs",
        Effect: "Allow",
        Action: "s3:GetObject",
        Resource: [
          { "Fn::Join": ["", [bucketArn, "/fact-sheet/fact_sheet.yaml"]] },
          { "Fn::Join": ["", [bucketArn, "/profile/profile.yaml"]] },
        ],
      },
      {
        Sid: "ApplyPostingScreen",
        Effect: "Allow",
        Action: "bedrock:ApplyGuardrail",
        Resource: [
          // The profile in every Region it routes to (CDK lists literal ARNs first).
          `arn:aws:bedrock:us-east-1:${ACCOUNT}:guardrail-profile/us.guardrail.v1:0`,
          `arn:aws:bedrock:us-east-2:${ACCOUNT}:guardrail-profile/us.guardrail.v1:0`,
          `arn:aws:bedrock:us-west-2:${ACCOUNT}:guardrail-profile/us.guardrail.v1:0`,
          ref(guardrail.guardrail.attrGuardrailArn),
        ],
      },
      // AWS's three-part policy for a global cross-Region inference profile.
      {
        Sid: "InvokeScoringProfile",
        Effect: "Allow",
        Action: "bedrock:InvokeModel",
        Resource: PROFILE_ARN,
        Condition: { StringEquals: { "aws:RequestedRegion": "us-east-2" } },
      },
      {
        Sid: "InvokeScoringModelInRegion",
        Effect: "Allow",
        Action: "bedrock:InvokeModel",
        Resource: "arn:aws:bedrock:us-east-2::foundation-model/anthropic.claude-sonnet-4-6",
        Condition: {
          StringEquals: {
            "aws:RequestedRegion": "us-east-2",
            "bedrock:InferenceProfileArn": PROFILE_ARN,
          },
        },
      },
      {
        Sid: "InvokeScoringModelGlobally",
        Effect: "Allow",
        Action: "bedrock:InvokeModel",
        Resource: "arn:aws:bedrock:::foundation-model/anthropic.claude-sonnet-4-6",
        Condition: {
          StringEquals: {
            "aws:RequestedRegion": "unspecified",
            "bedrock:InferenceProfileArn": PROFILE_ARN,
          },
        },
      },
    ]);
  });

  test("nothing in the poll's policy mentions Bedrock or S3", () => {
    const text = JSON.stringify(statements(roleOf(poll)));
    assert.doesNotMatch(text, /bedrock|s3:/);
  });
});

describe("alarms", () => {
  const topic = only("AWS::SNS::Topic");

  test("the alerts topic has no subscriber, refuses requests without TLS, and takes budget alerts", () => {
    assert.equal(topic.props["TopicName"], "shortlist-alerts");
    template.resourceCountIs("AWS::SNS::Subscription", 0);
    template.hasResourceProperties("AWS::SNS::TopicPolicy", {
      PolicyDocument: {
        Statement: [
          Match.objectLike({
            Effect: "Deny",
            Condition: { Bool: { "aws:SecureTransport": "false" } },
          }),
          {
            Sid: "BudgetsPublish",
            Effect: "Allow",
            Principal: { Service: "budgets.amazonaws.com" },
            Action: "sns:Publish",
            Resource: { Ref: topic.id },
            Condition: { StringEquals: { "aws:SourceAccount": ACCOUNT } },
          },
        ],
      },
    });
  });

  test("any message in the dead-letter queue raises an alarm", () => {
    template.hasResourceProperties("AWS::CloudWatch::Alarm", {
      AlarmName: "shortlist-scoring-dead-letters",
      Namespace: "AWS/SQS",
      MetricName: "ApproximateNumberOfMessagesVisible",
      Dimensions: [{ Name: "QueueName", Value: { "Fn::GetAtt": [deadLetters.id, "QueueName"] } }],
      Statistic: "Maximum",
      Threshold: 1,
      ComparisonOperator: "GreaterThanOrEqualToThreshold",
      EvaluationPeriods: 1,
      TreatMissingData: "notBreaching",
      AlarmActions: [{ Ref: topic.id }],
    });
  });

  test("any failed poll raises an alarm", () => {
    template.hasResourceProperties("AWS::CloudWatch::Alarm", {
      AlarmName: "shortlist-intake-poll-errors",
      Namespace: "AWS/Lambda",
      MetricName: "Errors",
      Dimensions: [{ Name: "FunctionName", Value: { Ref: poll.id } }],
      Statistic: "Sum",
      Threshold: 1,
      ComparisonOperator: "GreaterThanOrEqualToThreshold",
      TreatMissingData: "notBreaching",
      AlarmActions: [{ Ref: topic.id }],
    });
  });
});

describe("Lambda bundle", () => {
  /** Package names in a requirements file, normalized as pip does. */
  const names = (text: string): string[] =>
    text
      .split("\n")
      .map((line) => /^([A-Za-z0-9][A-Za-z0-9._-]*)/.exec(line)?.[1])
      .filter((name): name is string => name !== undefined)
      .map((name) => name.toLowerCase().replace(/[._]/g, "-"));
  const inputLines = readFileSync(join(LAMBDA_REQUIREMENTS_DIR, "requirements.in"), "utf-8")
    .split("\n")
    .filter((line) => line.trim() !== "" && !line.startsWith("#"));

  test("each package it ships has the specifier pyproject.toml declares", () => {
    const pyproject = readFileSync(new URL("../../pyproject.toml", import.meta.url), "utf-8");
    const block = /\ndependencies = \[([\s\S]*?)\n\]/.exec(pyproject)?.[1] ?? "";
    const declared = [...block.matchAll(/^\s*"([^"]+)",/gm)].map((m) => m[1]);
    for (const line of inputLines) {
      assert.ok(declared.includes(line), `${line} is not a pyproject.toml dependency`);
    }
  });

  test("the lock pins every listed package, each with hashes", () => {
    const lock = readFileSync(LAMBDA_REQUIREMENTS, "utf-8");
    const pinned = names(lock);
    for (const name of names(inputLines.join("\n"))) {
      assert.ok(pinned.includes(name), `${name} is not in requirements.txt`);
    }
    for (const entry of lock.split(/\n(?=[a-z])/).filter((e) => /^[a-z]/.test(e))) {
      assert.match(entry, /^\S+==\S+ \\\n\s+--hash=sha256:[0-9a-f]{64}/, entry.split("\n")[0]);
    }
  });

  test("the handlers import no third-party package the bundle lacks", () => {
    const python = ["python3.12", "python3"].find((candidate) => {
      const probe = spawnSync(candidate, ["-c", "import sys; exit(sys.version_info < (3, 12))"]);
      return probe.status === 0;
    });
    assert.ok(python, "this test needs Python 3.12 or later on PATH");
    const scan = spawnSync(
      python,
      [
        "-I",
        join(LAMBDA_REQUIREMENTS_DIR, "third_party_imports.py"),
        PYTHON_SOURCE,
        "shortlist.intake.handler",
      ],
      { encoding: "utf-8" },
    );
    assert.equal(scan.status, 0, scan.stderr);
    const imported = JSON.parse(scan.stdout) as string[];
    // Import names that differ from the package name. botocore ships as boto3's dependency.
    const packageOf: Record<string, string> = { yaml: "pyyaml", botocore: "boto3" };
    const listed = names(inputLines.join("\n"));
    for (const module of imported) {
      const name = packageOf[module] ?? module;
      assert.ok(listed.includes(name), `the handlers import ${module}; add it to requirements.in`);
    }
    assert.ok(imported.includes("pydantic"));
  });

  test("the asset changes when the lock, the source or a schema changes", () => {
    const dir = mkdtempSync(join(tmpdir(), "intake-code-"));
    const source = join(dir, "src");
    const schemas = join(dir, "schemas");
    const lock = join(dir, "requirements.txt");
    cpSync(join(PYTHON_SOURCE, "shortlist", "intake"), join(source, "shortlist", "intake"), {
      recursive: true,
    });
    cpSync(SCHEMA_SOURCE, schemas, { recursive: true });
    writeFileSync(lock, "a==1\n");
    const first = intakeCodeHash(source, schemas, lock);
    assert.equal(intakeCodeHash(source, schemas, lock), first);
    writeFileSync(lock, "a==2\n");
    const relocked = intakeCodeHash(source, schemas, lock);
    writeFileSync(join(source, "shortlist", "intake", "handler.py"), "# edited\n");
    const edited = intakeCodeHash(source, schemas, lock);
    writeFileSync(join(schemas, "fact_sheet.schema.json"), "{}");
    const reschema = intakeCodeHash(source, schemas, lock);
    assert.equal(new Set([first, relocked, edited, reschema]).size, 4);
  });

  test("both Lambdas run the same asset", () => {
    assert.deepEqual(poll.props["Code"], scoring.props["Code"]);
  });
});

describe("spend shutoff (D39)", () => {
  const stop = only("AWS::IAM::ManagedPolicy");
  const action = only("AWS::Budgets::BudgetsAction");
  const shutoffRole = find("AWS::IAM::Role", {
    AssumeRolePolicyDocument: Match.objectLike({
      Statement: [Match.objectLike({ Principal: { Service: "budgets.amazonaws.com" } })],
    }),
  });

  test("the stop policy denies every model call, screen and queue send, and grants nothing", () => {
    assert.equal(stop.props["ManagedPolicyName"], "shortlist-spend-stop");
    assert.deepEqual((stop.props["PolicyDocument"] as Json)["Statement"], [
      { Sid: "StopSpending", Effect: "Deny", Action: [...SHUTOFF_ACTIONS], Resource: "*" },
    ]);
    assert.equal(stop.props["Roles"], undefined);
  });

  test("Budgets attaches it to both intake roles at $45 actual, without asking", () => {
    assert.deepEqual(
      {
        BudgetName: action.props["BudgetName"],
        ActionType: action.props["ActionType"],
        ApprovalModel: action.props["ApprovalModel"],
        NotificationType: action.props["NotificationType"],
        ActionThreshold: action.props["ActionThreshold"],
      },
      {
        BudgetName: "shortlist-monthly",
        ActionType: "APPLY_IAM_POLICY",
        ApprovalModel: "AUTOMATIC",
        NotificationType: "ACTUAL",
        ActionThreshold: { Type: "ABSOLUTE_VALUE", Value: 45 },
      },
    );
    assert.deepEqual(action.props["Definition"], {
      IamActionDefinition: {
        PolicyArn: { Ref: stop.id },
        Roles: [{ Ref: roleOf(poll) }, { Ref: roleOf(scoring) }],
      },
    });
    assert.deepEqual(action.props["ExecutionRoleArn"], { "Fn::GetAtt": [shutoffRole.id, "Arn"] });
    assert.deepEqual(action.props["Subscribers"], [
      { Type: "SNS", Address: { Ref: only("AWS::SNS::Topic").id } },
    ]);
  });

  test("its role trusts only this account's budgets and may attach only the stop policy", () => {
    assert.deepEqual(
      ((shutoffRole.props["AssumeRolePolicyDocument"] as Json)["Statement"] as Json[])[0],
      {
        Effect: "Allow",
        Principal: { Service: "budgets.amazonaws.com" },
        Action: "sts:AssumeRole",
        Condition: {
          StringEquals: { "aws:SourceAccount": ACCOUNT },
          ArnLike: { "aws:SourceArn": `arn:aws:budgets::${ACCOUNT}:budget/*` },
        },
      },
    );
    assert.deepEqual(statements(shutoffRole.id), [
      {
        Sid: "AttachSpendStop",
        Effect: "Allow",
        Action: ["iam:AttachRolePolicy", "iam:DetachRolePolicy"],
        Resource: [
          { "Fn::GetAtt": [roleOf(poll), "Arn"] },
          { "Fn::GetAtt": [roleOf(scoring), "Arn"] },
        ],
        Condition: { ArnEquals: { "iam:PolicyARN": { Ref: stop.id } } },
      },
    ]);
  });

  test("the action waits for its role's policy and the topic's policy", () => {
    const resources = template.toJSON()["Resources"] as Record<string, Json>;
    const dependsOn = (resources[action.id] as Json)["DependsOn"] as string[];
    const policy = Object.keys(template.findResources("AWS::IAM::Policy")).find((id) =>
      id.startsWith("ShutoffRole"),
    );
    const topicPolicy = Object.keys(template.findResources("AWS::SNS::TopicPolicy"))[0];
    assert.ok(policy && dependsOn.includes(policy), "role policy");
    assert.ok(topicPolicy && dependsOn.includes(topicPolicy), "topic policy");
  });
});

test("outputs the queue URLs and the alerts topic", () => {
  const outputs = template.toJSON()["Outputs"] as Json;
  for (const name of ["ScoringQueueUrl", "ScoringDeadLetterQueueUrl", "AlertsTopicArn"]) {
    assert.ok(name in outputs, name);
  }
});

test("depends on DataStack and GuardrailStack", () => {
  const deps = intake.dependencies.map((stack: Stack) => stack.stackName).sort();
  assert.deepEqual(deps, [data.stackName, guardrail.stackName].sort());
});

test("cdk-nag reports nothing", () => {
  const checked = new App({ context: CONTEXT });
  build(checked);
  Validations.of(checked).addPlugins(new AwsSolutionsChecks(checked));
  assert.doesNotThrow(() => checked.synth());
});
