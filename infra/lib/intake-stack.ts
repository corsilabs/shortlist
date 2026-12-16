import {
  CfnOutput,
  Duration,
  RemovalPolicy,
  Stack,
  type StackProps,
  Validations,
} from "aws-cdk-lib";
import { CfnGuardrail, CfnGuardrailVersion } from "aws-cdk-lib/aws-bedrock";
import { CfnBudgetsAction } from "aws-cdk-lib/aws-budgets";
import {
  Alarm,
  ComparisonOperator,
  type IAlarmAction,
  TreatMissingData,
} from "aws-cdk-lib/aws-cloudwatch";
import { SnsAction } from "aws-cdk-lib/aws-cloudwatch-actions";
import {
  Effect,
  ManagedPolicy,
  PolicyStatement,
  Role,
  ServicePrincipal,
} from "aws-cdk-lib/aws-iam";
import type { IKey } from "aws-cdk-lib/aws-kms";
import {
  Architecture,
  type AssetCode,
  EventSourceMapping,
  Function as LambdaFunction,
  type IFunction,
  Runtime,
} from "aws-cdk-lib/aws-lambda";
import { type CfnLogGroup, LogGroup, RetentionDays } from "aws-cdk-lib/aws-logs";
import type { IDatabaseCluster } from "aws-cdk-lib/aws-rds";
import type { IBucket } from "aws-cdk-lib/aws-s3";
import { CfnSchedule } from "aws-cdk-lib/aws-scheduler";
import { Topic } from "aws-cdk-lib/aws-sns";
import { type IQueue, Queue, QueueEncryption } from "aws-cdk-lib/aws-sqs";
import type { Construct } from "constructs";
import { GUARDRAIL_PROFILE_ID, GUARDRAIL_PROFILE_REGIONS } from "./guardrail-stack.js";
import { intakeCode } from "./intake-code.js";

/** The only documents the scorer reads (D35): the owner's profile and fact sheet. */
export const SCORING_INPUT_KEYS = ["profile/profile.yaml", "fact-sheet/fact_sheet.yaml"] as const;

/** The Data API calls a store makes: statements, batches and transactions. */
export const DATA_API_ACTIONS = [
  "rds-data:BatchExecuteStatement",
  "rds-data:BeginTransaction",
  "rds-data:CommitTransaction",
  "rds-data:ExecuteStatement",
  "rds-data:RollbackTransaction",
] as const;

/**
 * D37 settings. The scoring timeout covers one posting's worst case: the store waiting up
 * to 55 s for a paused database to resume, up to 13 guardrail checks for a 60,000-character
 * posting (5,000 characters each, overlapping by 500; about 15 s), and two Haiku calls when
 * the first reply is repaired (up to about 30 s each with the SDK's retries). That is about
 * 130 s, so 180 s leaves headroom; a typical posting takes about 5 s.
 */
export const INTAKE = {
  pollTimeout: Duration.minutes(15),
  scoringTimeout: Duration.seconds(180),
  /** Six times the scoring timeout, so a message is not redelivered while still in work. */
  visibilityTimeout: Duration.seconds(1080),
  maxReceiveCount: 3,
  deadLetterRetention: Duration.days(14),
  scoringMaxConcurrency: 2,
  pollEvery: Duration.hours(6),
  flexibleWindow: Duration.minutes(30),
} as const;

export interface IntakeStackProps extends StackProps {
  /** DataStack's Aurora cluster; the Lambdas reach it only through the Data API. */
  readonly cluster: IDatabaseCluster;
  /** The RDS-managed master secret the Data API signs in with. */
  readonly secretArn: string;
  /** The database name inside the cluster. */
  readonly databaseName: string;
  /** The data key that encrypts the secret and the documents bucket. */
  readonly dataKey: IKey;
  /** The documents bucket holding the profile and fact sheet. */
  readonly documents: IBucket;
  /** GuardrailStack's prompt-attack screen. */
  readonly guardrail: CfnGuardrail;
  /** The guardrail's published version; callers never use DRAFT. */
  readonly guardrailVersion: CfnGuardrailVersion;
  /** The `global.` inference profile ID the scorer calls. */
  readonly scoringModelId: string;
  /** Whether the 6-hourly schedule fires. */
  readonly scheduleEnabled: boolean;
  /** D39: the most screening and scoring may spend in a calendar month, in US dollars. */
  readonly spendLimitUsd: number;
  /** D39: the account budget the shutoff acts on. */
  readonly budgetName: string;
  /** D39: the month's actual spend, in US dollars, at which the shutoff fires. */
  readonly shutoffUsd: number;
  /** The account budget's monthly limit, in US dollars; the shutoff must fire below it. */
  readonly monthlyBudgetUsd: number;
}

/** D39: what the shutoff denies the intake roles: every model call, screen and queue send. */
export const SHUTOFF_ACTIONS = [
  "bedrock:ApplyGuardrail",
  "bedrock:InvokeModel",
  "bedrock:InvokeModelWithResponseStream",
  "sqs:SendMessage",
] as const;

/**
 * The scheduled intake run (D37): two Lambdas joined by an SQS queue.
 *
 * - **Poll.** EventBridge Scheduler runs it every 6 hours, within a 30-minute flexible
 *   window. It polls the due boards, saves what changed through the Data API and sends one
 *   message per new or edited posting. It has no Bedrock permission and reads no documents.
 * - **Score.** The queue's consumer: one message at a time, at most two at once. It screens
 *   the posting with the guardrail, scores it with Haiku 5.5 and writes the result. A failed
 *   message is retried; after the third receive it moves to the dead-letter queue.
 * - **Alarms.** Any message in the dead-letter queue, and any failed poll, notify the
 *   `shortlist-alerts` topic. The topic has no subscriber yet.
 * - **Spend limit (D39).** Both Lambdas get `MONTHLY_SPEND_LIMIT_USD`: the scorer stops
 *   scoring and the poll stops queueing once the month's counted spend reaches it. If AWS's
 *   own bill reaches the shutoff anyway, AWS Budgets attaches a deny policy to both roles.
 *
 * Each Lambda has its own role, and every permission is written out here and pinned in
 * test/intake-stack.test.ts.
 */
export class IntakeStack extends Stack {
  /** The poll Lambda, started by the schedule. */
  public readonly pollFunction: IFunction;
  /** The scoring Lambda, the queue's consumer. */
  public readonly scoringFunction: IFunction;
  /** The scoring queue. */
  public readonly queue: IQueue;
  /** Where a posting goes after three failed scoring attempts. */
  public readonly deadLetterQueue: IQueue;

  public constructor(scope: Construct, id: string, props: IntakeStackProps) {
    super(scope, id, {
      description: "Shortlist: scheduled board polls, scoring queue and scorer (D37)",
      ...props,
    });
    if (!props.scoringModelId.startsWith("global.")) {
      throw new Error(
        `scoringModelId must be a global. inference profile: ${props.scoringModelId}`,
      );
    }
    if (
      !(props.spendLimitUsd > 0) ||
      !(props.spendLimitUsd < props.shutoffUsd) ||
      !(props.shutoffUsd < props.monthlyBudgetUsd)
    ) {
      throw new Error(
        "need 0 < spendLimitUsd < shutoffUsd < monthlyBudgetUsd (D39): " +
          `${String(props.spendLimitUsd)}, ${String(props.shutoffUsd)}, ${String(props.monthlyBudgetUsd)}`,
      );
    }
    const spendLimit = { MONTHLY_SPEND_LIMIT_USD: String(props.spendLimitUsd) };

    // --- Queues --------------------------------------------------------------------------
    // SQS-managed encryption: the messages are public postings, and a customer-managed key
    // would add a key policy and KMS calls to both Lambdas for no gain.
    const deadLetterQueue = new Queue(this, "ScoringDeadLetterQueue", {
      encryption: QueueEncryption.SQS_MANAGED,
      enforceSSL: true,
      retentionPeriod: INTAKE.deadLetterRetention,
    });
    const queue = new Queue(this, "ScoringQueue", {
      encryption: QueueEncryption.SQS_MANAGED,
      enforceSSL: true,
      visibilityTimeout: INTAKE.visibilityTimeout,
      deadLetterQueue: { queue: deadLetterQueue, maxReceiveCount: INTAKE.maxReceiveCount },
    });
    this.queue = queue;
    this.deadLetterQueue = deadLetterQueue;

    // --- Lambdas -------------------------------------------------------------------------
    const code = intakeCode();
    const database = {
      DB_CLUSTER_ARN: props.cluster.clusterArn,
      DB_SECRET_ARN: props.secretArn,
      DB_NAME: props.databaseName,
    };

    const poll = this.intakeFunction("Poll", {
      description: "Polls the due job boards and queues new or edited postings (D37)",
      handler: "shortlist.intake.handler.poll_handler",
      code,
      timeout: INTAKE.pollTimeout,
      environment: { ...database, ...spendLimit, SCORING_QUEUE_URL: queue.queueUrl },
    });
    this.pollFunction = poll.fn;
    this.allowDatabase(poll.role, props);
    poll.role.addToPolicy(
      new PolicyStatement({
        sid: "SendToScoringQueue",
        actions: ["sqs:SendMessage"],
        resources: [queue.queueArn],
      }),
    );

    const scoring = this.intakeFunction("Scoring", {
      description: "Screens and scores one queued posting (D35, D37)",
      handler: "shortlist.intake.handler.scoring_handler",
      code,
      timeout: INTAKE.scoringTimeout,
      environment: {
        ...database,
        DOCUMENTS_BUCKET: props.documents.bucketName,
        GUARDRAIL_ID: props.guardrail.attrGuardrailId,
        GUARDRAIL_VERSION: props.guardrailVersion.attrVersion,
        SCORING_MODEL_ID: props.scoringModelId,
        ...spendLimit,
      },
    });
    this.scoringFunction = scoring.fn;
    this.allowDatabase(scoring.role, props);
    scoring.role.addToPolicy(
      new PolicyStatement({
        sid: "ConsumeScoringQueue",
        actions: [
          "sqs:ChangeMessageVisibility",
          "sqs:DeleteMessage",
          "sqs:GetQueueAttributes",
          "sqs:ReceiveMessage",
        ],
        resources: [queue.queueArn],
      }),
    );
    scoring.role.addToPolicy(
      new PolicyStatement({
        sid: "ReadScoringInputs",
        actions: ["s3:GetObject"],
        resources: SCORING_INPUT_KEYS.map((key) => props.documents.arnForObjects(key)),
      }),
    );
    this.allowScreenAndModel(scoring.role, props);

    // Written out rather than `addEventSource`, which would also grant the queue's whole
    // consume set (including sqs:GetQueueUrl) through a policy this stack does not pin.
    new EventSourceMapping(this, "ScoringQueueSource", {
      target: scoring.fn,
      eventSourceArn: queue.queueArn,
      batchSize: 1,
      maxConcurrency: INTAKE.scoringMaxConcurrency,
      reportBatchItemFailures: true,
    });

    // --- Schedule ------------------------------------------------------------------------
    // Scheduler invokes the poll asynchronously. Lambda's own retries are off: a run that
    // fails is retried by the next one 6 hours later, and the error alarm says so. Runs
    // cannot overlap: they are at least 5.5 hours apart and stop within 15 minutes.
    poll.fn.configureAsyncInvoke({ retryAttempts: 0 });
    // Written as the L1 resource so the role's policy is exactly one action on the
    // unqualified function; the L2 target would also grant every version (`:*`).
    const scheduleName = "shortlist-intake-poll";
    // Scheduler presents the schedule GROUP's ARN as aws:SourceArn, and AWS says not to
    // scope it to one schedule ("Confused deputy prevention", EventBridge Scheduler guide).
    // A schedule's own ARN here made the first deploy fail with "The execution role you
    // provide must allow AWS EventBridge Scheduler to assume the role".
    const scheduleGroupArn = `arn:${this.partition}:scheduler:${this.region}:${this.account}:schedule-group/default`;
    const scheduleRole = new Role(this, "ScheduleRole", {
      assumedBy: new ServicePrincipal("scheduler.amazonaws.com", {
        conditions: {
          StringEquals: { "aws:SourceAccount": this.account, "aws:SourceArn": scheduleGroupArn },
        },
      }),
      description: "Lets EventBridge Scheduler start the intake poll",
    });
    scheduleRole.addToPolicy(
      new PolicyStatement({
        sid: "StartPoll",
        actions: ["lambda:InvokeFunction"],
        resources: [poll.fn.functionArn],
      }),
    );
    new CfnSchedule(this, "PollSchedule", {
      name: scheduleName,
      description: "Starts the intake poll every 6 hours (D37)",
      scheduleExpression: `rate(${String(INTAKE.pollEvery.toHours())} hours)`,
      flexibleTimeWindow: {
        mode: "FLEXIBLE",
        maximumWindowInMinutes: INTAKE.flexibleWindow.toMinutes(),
      },
      state: props.scheduleEnabled ? "ENABLED" : "DISABLED",
      target: {
        arn: poll.fn.functionArn,
        roleArn: scheduleRole.roleArn,
        // Retries cover Scheduler failing to reach Lambda, not the poll failing.
        retryPolicy: { maximumRetryAttempts: 3, maximumEventAgeInSeconds: 3600 },
      },
    });

    // --- Alarms --------------------------------------------------------------------------
    // Holds alarm state changes only. SNS's AWS-managed key cannot be used by CloudWatch
    // alarms, and a customer-managed key would cost $1 a month to protect no data.
    const alerts = new Topic(this, "Alerts", {
      topicName: "shortlist-alerts",
      displayName: "Shortlist alerts",
      enforceSSL: true,
    });
    Validations.of(alerts).acknowledge({
      id: "AwsSolutions-SNS2",
      reason:
        "Carries CloudWatch alarm notifications only; CloudWatch cannot publish with SNS's AWS-managed key.",
    });
    const notify: IAlarmAction = new SnsAction(alerts);

    new Alarm(this, "DeadLetterAlarm", {
      alarmName: "shortlist-scoring-dead-letters",
      alarmDescription:
        "A posting failed scoring three times and is in the dead-letter queue (D37). Read the " +
        "scoring Lambda's log for the message ID, fix the cause, then redrive the queue.",
      metric: deadLetterQueue.metricApproximateNumberOfMessagesVisible({
        period: Duration.minutes(5),
        statistic: "Maximum",
      }),
      threshold: 1,
      comparisonOperator: ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      evaluationPeriods: 1,
      treatMissingData: TreatMissingData.NOT_BREACHING,
    }).addAlarmAction(notify);

    new Alarm(this, "PollErrorAlarm", {
      alarmName: "shortlist-intake-poll-errors",
      alarmDescription:
        "The intake poll failed or timed out (D37). Its log has the error; the next run is " +
        "in 6 hours and picks up whatever is still pending.",
      metric: poll.fn.metricErrors({ period: Duration.minutes(5), statistic: "Sum" }),
      threshold: 1,
      comparisonOperator: ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      evaluationPeriods: 1,
      treatMissingData: TreatMissingData.NOT_BREACHING,
    }).addAlarmAction(notify);

    // --- Spend shutoff (D39) ---------------------------------------------------------------
    // The backstop to the limit in code. AWS Budgets reads the bill, which runs hours behind,
    // and at the shutoff attaches this policy to both roles: an explicit deny that no allow
    // overrides. It stays attached until reversed by hand in the Budgets console.
    const spendStop = new ManagedPolicy(this, "SpendStop", {
      managedPolicyName: "shortlist-spend-stop",
      description: "Attached by AWS Budgets at the spend shutoff: no model calls or queueing (D39)",
      statements: [
        new PolicyStatement({
          sid: "StopSpending",
          effect: Effect.DENY,
          actions: [...SHUTOFF_ACTIONS],
          resources: ["*"],
        }),
      ],
    });
    Validations.of(spendStop).acknowledge({
      id: "AwsSolutions-IAM5",
      reason: "A deny on every resource: it stops all model calls and sends, and grants nothing.",
    });
    const shutoffRole = new Role(this, "ShutoffRole", {
      assumedBy: new ServicePrincipal("budgets.amazonaws.com", {
        conditions: {
          StringEquals: { "aws:SourceAccount": this.account },
          ArnLike: { "aws:SourceArn": `arn:${this.partition}:budgets::${this.account}:budget/*` },
        },
      }),
      description: "Lets AWS Budgets attach the spend-stop policy to the intake roles (D39)",
    });
    shutoffRole.addToPolicy(
      new PolicyStatement({
        sid: "AttachSpendStop",
        actions: ["iam:AttachRolePolicy", "iam:DetachRolePolicy"],
        resources: [poll.role.roleArn, scoring.role.roleArn],
        conditions: { ArnEquals: { "iam:PolicyARN": spendStop.managedPolicyArn } },
      }),
    );
    alerts.addToResourcePolicy(
      new PolicyStatement({
        sid: "BudgetsPublish",
        principals: [new ServicePrincipal("budgets.amazonaws.com")],
        actions: ["sns:Publish"],
        resources: [alerts.topicArn],
        conditions: { StringEquals: { "aws:SourceAccount": this.account } },
      }),
    );
    const shutoff = new CfnBudgetsAction(this, "SpendShutoff", {
      budgetName: props.budgetName,
      actionType: "APPLY_IAM_POLICY",
      approvalModel: "AUTOMATIC",
      notificationType: "ACTUAL",
      actionThreshold: { type: "ABSOLUTE_VALUE", value: props.shutoffUsd },
      definition: {
        iamActionDefinition: {
          policyArn: spendStop.managedPolicyArn,
          roles: [poll.role.roleName, scoring.role.roleName],
        },
      },
      executionRoleArn: shutoffRole.roleArn,
      subscribers: [{ type: "SNS", address: alerts.topicArn }],
    });
    // The role's policy and the topic's policy must exist before Budgets checks them.
    shutoff.node.addDependency(shutoffRole, alerts);

    new CfnOutput(this, "ScoringQueueUrl", { value: queue.queueUrl });
    new CfnOutput(this, "ScoringDeadLetterQueueUrl", { value: deadLetterQueue.queueUrl });
    new CfnOutput(this, "AlertsTopicArn", { value: alerts.topicArn });
  }

  /** A Python 3.12 arm64 Lambda with its own role and log group, and nothing else. */
  private intakeFunction(
    id: string,
    options: {
      description: string;
      handler: string;
      code: AssetCode;
      timeout: Duration;
      environment: Record<string, string>;
    },
  ): { fn: LambdaFunction; role: Role } {
    const logGroup = new LogGroup(this, `${id}Logs`, {
      retention: RetentionDays.ONE_YEAR,
      removalPolicy: RemovalPolicy.RETAIN,
    });
    const role = new Role(this, `${id}Role`, {
      assumedBy: new ServicePrincipal("lambda.amazonaws.com"),
      description: options.description,
    });
    role.addToPolicy(
      new PolicyStatement({
        sid: "WriteOwnLogs",
        actions: ["logs:CreateLogStream", "logs:PutLogEvents"],
        resources: [`${logGroup.logGroupArn}:*`],
      }),
    );
    const logGroupId = this.getLogicalId(logGroup.node.defaultChild as CfnLogGroup);
    Validations.of(role).acknowledge({
      id: `AwsSolutions-IAM5[Resource::<${logGroupId}.Arn>:*]`,
      reason: "Lambda names its log streams at run time; the group is this function's own.",
    });
    const fn = new LambdaFunction(this, id, {
      description: options.description,
      runtime: Runtime.PYTHON_3_12,
      architecture: Architecture.ARM_64,
      handler: options.handler,
      code: options.code,
      role,
      logGroup,
      memorySize: 512,
      timeout: options.timeout,
      environment: options.environment,
    });
    Validations.of(fn).acknowledge({
      id: "AwsSolutions-L1",
      reason: "The project pins Python 3.12 for every Lambda (AGENTS.md section 6).",
    });
    return { fn, role };
  }

  /** The Data API on the one cluster, its secret, and the key that encrypts the secret. */
  private allowDatabase(role: Role, props: IntakeStackProps): void {
    role.addToPolicy(
      new PolicyStatement({
        sid: "UseDataApi",
        actions: [...DATA_API_ACTIONS],
        resources: [props.cluster.clusterArn],
      }),
    );
    role.addToPolicy(
      new PolicyStatement({
        sid: "ReadDatabaseSecret",
        actions: ["secretsmanager:GetSecretValue"],
        resources: [props.secretArn],
      }),
    );
    // Decrypts the secret, and the profile and fact sheet (SSE-KMS under the same key).
    role.addToPolicy(
      new PolicyStatement({
        sid: "DecryptWithDataKey",
        actions: ["kms:Decrypt"],
        resources: [props.dataKey.keyArn],
      }),
    );
  }

  /**
   * The injection screen and the scoring model.
   *
   * - ApplyGuardrail on the guardrail, and on its guardrail profile in each Region the
   *   profile may route to (the Standard tier is cross-Region).
   * - InvokeModel through a `global.` profile, in AWS's three-part form: the profile in this
   *   Region; the model in this Region, only through that profile; and the Region-less
   *   global model ARN, only through that profile. Bedrock evaluates the last with
   *   `aws:RequestedRegion` set to `unspecified`. Nothing allows calling the model directly
   *   or through another profile.
   */
  private allowScreenAndModel(role: Role, props: IntakeStackProps): void {
    role.addToPolicy(
      new PolicyStatement({
        sid: "ApplyPostingScreen",
        actions: ["bedrock:ApplyGuardrail"],
        resources: [
          props.guardrail.attrGuardrailArn,
          ...GUARDRAIL_PROFILE_REGIONS.map(
            (region) =>
              `arn:${this.partition}:bedrock:${region}:${this.account}:guardrail-profile/${GUARDRAIL_PROFILE_ID}`,
          ),
        ],
      }),
    );
    const model = props.scoringModelId.slice("global.".length);
    const profileArn = `arn:${this.partition}:bedrock:${this.region}:${this.account}:inference-profile/${props.scoringModelId}`;
    role.addToPolicy(
      new PolicyStatement({
        sid: "InvokeScoringProfile",
        actions: ["bedrock:InvokeModel"],
        resources: [profileArn],
        conditions: { StringEquals: { "aws:RequestedRegion": this.region } },
      }),
    );
    role.addToPolicy(
      new PolicyStatement({
        sid: "InvokeScoringModelInRegion",
        actions: ["bedrock:InvokeModel"],
        resources: [`arn:${this.partition}:bedrock:${this.region}::foundation-model/${model}`],
        conditions: {
          StringEquals: {
            "aws:RequestedRegion": this.region,
            "bedrock:InferenceProfileArn": profileArn,
          },
        },
      }),
    );
    role.addToPolicy(
      new PolicyStatement({
        sid: "InvokeScoringModelGlobally",
        actions: ["bedrock:InvokeModel"],
        resources: [`arn:${this.partition}:bedrock:::foundation-model/${model}`],
        conditions: {
          StringEquals: {
            "aws:RequestedRegion": "unspecified",
            "bedrock:InferenceProfileArn": profileArn,
          },
        },
      }),
    );
  }
}
