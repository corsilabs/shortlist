import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import {
  CfnOutput,
  CustomResource,
  Duration,
  RemovalPolicy,
  Stack,
  type StackProps,
  Validations,
} from "aws-cdk-lib";
import {
  FlowLogDestination,
  FlowLogTrafficType,
  type IVpc,
  SecurityGroup,
  SubnetType,
  Vpc,
} from "aws-cdk-lib/aws-ec2";
import { AnyPrincipal, Effect, PolicyStatement, Role, ServicePrincipal } from "aws-cdk-lib/aws-iam";
import { type IKey, Key } from "aws-cdk-lib/aws-kms";
import { Architecture, Code, Function as LambdaFunction, Runtime } from "aws-cdk-lib/aws-lambda";
import { type CfnLogGroup, LogGroup, RetentionDays } from "aws-cdk-lib/aws-logs";
import {
  AuroraPostgresEngineVersion,
  CfnDBCluster,
  ClusterInstance,
  Credentials,
  DatabaseCluster,
  DatabaseClusterEngine,
  DBClusterStorageType,
  type IDatabaseCluster,
} from "aws-cdk-lib/aws-rds";
import {
  BlockPublicAccess,
  Bucket,
  BucketEncryption,
  type IBucket,
  ObjectOwnership,
} from "aws-cdk-lib/aws-s3";
import type { Construct } from "constructs";

/** The Python source tree. The migration Lambda ships only `shortlist/migrations` from it. */
const PYTHON_SOURCE = fileURLToPath(new URL("../../src", import.meta.url));
/** The versioned SQL migrations (D36). */
export const MIGRATIONS_DIR = join(PYTHON_SOURCE, "shortlist", "migrations", "sql");

/** KMS actions that read or create data under the key. Denied to the read-only roles. */
export const CRYPTO_ACTIONS = [
  "kms:Decrypt",
  "kms:Encrypt",
  "kms:GenerateDataKey*",
  "kms:ReEncrypt*",
  "kms:CreateGrant",
] as const;

/**
 * A fingerprint of every migration file, by name and content. It is a property of the
 * schema custom resource, so adding a migration changes it and the deploy applies it.
 */
export function migrationsHash(directory: string = MIGRATIONS_DIR): string {
  const hash = createHash("sha256");
  for (const name of readdirSync(directory)
    .filter((n) => n.endsWith(".sql"))
    .sort()) {
    hash
      .update(name)
      .update("\0")
      .update(readFileSync(join(directory, name)))
      .update("\0");
  }
  return hash.digest("hex");
}

export interface DataStackProps extends StackProps {
  /** The database name inside the cluster. */
  readonly databaseName: string;
  /** Two Availability Zones for the database subnets. Fixed, so synth needs no lookup. */
  readonly availabilityZones: readonly string[];
  /** The most Aurora capacity units the database may scale to; caps the hourly cost. */
  readonly maxCapacityAcu: number;
  /** The read-only role pull requests use for `cdk diff` (D32). */
  readonly diffRoleName: string;
  /** Qualifier used when the account was bootstrapped; part of CDK's lookup role name. */
  readonly bootstrapQualifier: string;
}

/**
 * Where Shortlist keeps its data (D6, D36): an Aurora Serverless v2 PostgreSQL database, an
 * S3 bucket for documents, and the customer-managed KMS key that encrypts both.
 *
 * - **Database.** One serverless writer that pauses at 0 ACU when idle and is reached only
 *   through the Data API, so no Lambda needs a network path to it. It sits in its own VPC
 *   with isolated subnets: no internet gateway, no NAT gateway, no inbound rule. RDS
 *   generates the master password, keeps it in Secrets Manager under the data key and
 *   rotates it itself.
 * - **Schema.** A custom resource applies the versioned SQL migrations in
 *   `src/shortlist/migrations/sql` through the Data API on every deploy that changes them.
 * - **Documents.** One versioned bucket for the fact sheet, profile, posting snapshots,
 *   manifests and rendered files (docs/data-model.md). Raw email belongs to EmailStack.
 * - **Key.** Rotated yearly. Its policy denies the read-only diff and lookup roles every
 *   cryptographic action, so a pull request's `cdk diff` can never read the data.
 *
 * The database, bucket, key and logs outlive the stack: deletion protection is on, and
 * deleting the stack keeps them (the database as a final snapshot).
 */
export class DataStack extends Stack {
  /** The customer-managed key that encrypts the database, its secret and the documents. */
  public readonly key: IKey;
  /** The documents bucket. */
  public readonly documents: IBucket;
  /** The Aurora cluster. Later stacks reach it through the Data API. */
  public readonly cluster: IDatabaseCluster;
  /** The ARN of the RDS-managed master secret the Data API needs. */
  public readonly secretArn: string;
  private readonly zones: readonly string[];

  /**
   * The zones from config, so neither synth nor `cdk diff` looks them up in the account (a
   * lookup would write the account's zones, and its ID, to cdk.context.json).
   */
  public override get availabilityZones(): string[] {
    return [...this.zones];
  }

  public constructor(scope: Construct, id: string, props: DataStackProps) {
    super(scope, id, {
      description: "Shortlist: Aurora Serverless v2, documents bucket, data key (D6, D36)",
      ...props,
    });
    this.zones = props.availabilityZones;

    // --- Key -----------------------------------------------------------------------------
    this.key = new Key(this, "DataKey", {
      alias: "alias/shortlist-data",
      description: "Encrypts Shortlist's database, its secret and the documents bucket",
      enableKeyRotation: true,
      removalPolicy: RemovalPolicy.RETAIN,
    });
    const readOnlyRoleArns = [
      props.diffRoleName,
      `cdk-${props.bootstrapQualifier}-lookup-role-${this.account}-${this.region}`,
    ].map((name) => `arn:${this.partition}:iam::${this.account}:role/${name}`);
    this.key.addToResourcePolicy(
      new PolicyStatement({
        sid: "DenyReadOnlyRoles",
        effect: Effect.DENY,
        principals: [new AnyPrincipal()],
        actions: [...CRYPTO_ACTIONS],
        resources: ["*"],
        conditions: { ArnEquals: { "aws:PrincipalArn": readOnlyRoleArns } },
      }),
    );

    // --- Logs ----------------------------------------------------------------------------
    // S3 access logs and VPC flow logs. S3 cannot deliver access logs to a bucket encrypted
    // with a customer-managed key, so this one uses S3-managed keys; it holds no personal data.
    const logBucket = new Bucket(this, "AccessLogs", {
      encryption: BucketEncryption.S3_MANAGED,
      blockPublicAccess: BlockPublicAccess.BLOCK_ALL,
      objectOwnership: ObjectOwnership.BUCKET_OWNER_ENFORCED,
      enforceSSL: true,
      minimumTLSVersion: 1.2,
      lifecycleRules: [{ expiration: Duration.days(365) }],
      removalPolicy: RemovalPolicy.RETAIN,
    });
    // aws-cdk-lib's classes do not satisfy their own interfaces under
    // exactOptionalPropertyTypes (an optional getter returns undefined), hence the casts.
    const logs = logBucket as IBucket;

    // --- Documents -----------------------------------------------------------------------
    const documents = new Bucket(this, "Documents", {
      encryption: BucketEncryption.KMS,
      encryptionKey: this.key,
      bucketKeyEnabled: true,
      versioned: true,
      blockPublicAccess: BlockPublicAccess.BLOCK_ALL,
      objectOwnership: ObjectOwnership.BUCKET_OWNER_ENFORCED,
      enforceSSL: true,
      minimumTLSVersion: 1.2,
      serverAccessLogsBucket: logs,
      serverAccessLogsPrefix: "s3/documents/",
      // Old versions are kept: a manifest records the fact sheet's version ID (data model).
      lifecycleRules: [{ abortIncompleteMultipartUploadAfter: Duration.days(7) }],
      removalPolicy: RemovalPolicy.RETAIN,
    });
    this.documents = documents as IBucket;

    // --- Network -------------------------------------------------------------------------
    const network = new Vpc(this, "Network", {
      availabilityZones: this.availabilityZones,
      natGateways: 0,
      createInternetGateway: false,
      subnetConfiguration: [
        { name: "database", subnetType: SubnetType.PRIVATE_ISOLATED, cidrMask: 24 },
      ],
      flowLogs: {
        all: {
          destination: FlowLogDestination.toS3(logs, "vpc-flow-logs/"),
          trafficType: FlowLogTrafficType.ALL,
        },
      },
    });
    const vpc = network as IVpc;
    const databaseSecurityGroup = new SecurityGroup(this, "DatabaseSecurityGroup", {
      vpc,
      description: "Shortlist database: no inbound rule; reached only through the Data API",
      allowAllOutbound: false,
    });

    // --- Database ------------------------------------------------------------------------
    const clusterIdentifier = "shortlist";
    // Created here so its retention is set; RDS writes to it once log export is on.
    const databaseLogs = new LogGroup(this, "DatabaseLogs", {
      logGroupName: `/aws/rds/cluster/${clusterIdentifier}/postgresql`,
      retention: RetentionDays.ONE_YEAR,
      removalPolicy: RemovalPolicy.RETAIN,
    });
    this.cluster = new DatabaseCluster(this, "Database", {
      clusterIdentifier,
      engine: DatabaseClusterEngine.auroraPostgres({
        version: AuroraPostgresEngineVersion.VER_16_13,
      }),
      writer: ClusterInstance.serverlessV2("Writer", { publiclyAccessible: false }),
      serverlessV2MinCapacity: 0,
      serverlessV2MaxCapacity: props.maxCapacityAcu,
      serverlessV2AutoPauseDuration: Duration.minutes(5),
      enableDataApi: true,
      storageType: DBClusterStorageType.AURORA,
      storageEncryptionKey: this.key,
      manageMasterUserPassword: true,
      credentials: Credentials.fromUsername("postgres", { encryptionKey: this.key }),
      defaultDatabaseName: props.databaseName,
      // Required by the AWS Solutions checks (RDS6). Nothing signs in this way yet; it lets a
      // later service use a short-lived IAM token instead of the master secret.
      iamAuthentication: true,
      vpc,
      vpcSubnets: { subnetType: SubnetType.PRIVATE_ISOLATED },
      securityGroups: [databaseSecurityGroup],
      backup: { retention: Duration.days(7) },
      cloudwatchLogsExports: ["postgresql"],
      copyTagsToSnapshot: true,
      deletionProtection: true,
      removalPolicy: RemovalPolicy.SNAPSHOT,
    });
    // RDS would create the log group itself if it got there first, and the deploy would fail.
    this.cluster.node.addDependency(databaseLogs);
    this.secretArn = (this.cluster.node.defaultChild as CfnDBCluster).attrMasterUserSecretSecretArn;

    // --- Schema --------------------------------------------------------------------------
    this.addSchema(props.databaseName);

    // --- Outputs for later stacks --------------------------------------------------------
    new CfnOutput(this, "ClusterArn", { value: this.cluster.clusterArn });
    new CfnOutput(this, "SecretArn", { value: this.secretArn });
    new CfnOutput(this, "DatabaseName", { value: props.databaseName });
    new CfnOutput(this, "DocumentsBucketName", { value: this.documents.bucketName });
    new CfnOutput(this, "DataKeyArn", { value: this.key.keyArn });
  }

  /**
   * A Lambda-backed custom resource that applies the SQL migrations through the Data API
   * (D36). It runs on create and whenever the migration files change, after the database
   * exists, and fails the deploy if a migration fails.
   */
  private addSchema(databaseName: string): void {
    const logGroup = new LogGroup(this, "SchemaMigratorLogs", {
      retention: RetentionDays.ONE_YEAR,
      removalPolicy: RemovalPolicy.RETAIN,
    });
    const role = new Role(this, "SchemaMigratorRole", {
      assumedBy: new ServicePrincipal("lambda.amazonaws.com"),
      description: "Applies Shortlist's SQL migrations through the Data API",
    });
    role.addToPolicy(
      new PolicyStatement({
        sid: "WriteOwnLogs",
        actions: ["logs:CreateLogStream", "logs:PutLogEvents"],
        resources: [`${logGroup.logGroupArn}:*`],
      }),
    );
    role.addToPolicy(
      new PolicyStatement({
        sid: "RunMigrations",
        actions: [
          "rds-data:BeginTransaction",
          "rds-data:CommitTransaction",
          "rds-data:ExecuteStatement",
          "rds-data:RollbackTransaction",
        ],
        resources: [this.cluster.clusterArn],
      }),
    );
    role.addToPolicy(
      new PolicyStatement({
        sid: "ReadDatabaseSecret",
        actions: ["secretsmanager:GetSecretValue"],
        resources: [this.secretArn],
      }),
    );
    role.addToPolicy(
      new PolicyStatement({
        sid: "DecryptDatabaseSecret",
        actions: ["kms:Decrypt"],
        resources: [this.key.keyArn],
      }),
    );
    const logGroupId = this.getLogicalId(logGroup.node.defaultChild as CfnLogGroup);
    Validations.of(role).acknowledge({
      id: `AwsSolutions-IAM5[Resource::<${logGroupId}.Arn>:*]`,
      reason: "Lambda names its log streams at run time; the group is this function's own.",
    });

    const migrator = new LambdaFunction(this, "SchemaMigrator", {
      description: "Applies Shortlist's SQL migrations (D36)",
      runtime: Runtime.PYTHON_3_12,
      architecture: Architecture.ARM_64,
      handler: "shortlist.migrations.custom_resource.on_event",
      code: Code.fromAsset(PYTHON_SOURCE, {
        exclude: [
          "*",
          "!shortlist",
          "!shortlist/__init__.py",
          "!shortlist/migrations",
          "!shortlist/migrations/**",
          "**/__pycache__",
        ],
      }),
      role,
      logGroup,
      memorySize: 256,
      // Covers a resume from a day's pause (30 s or more) with room for the retries.
      timeout: Duration.minutes(5),
    });
    Validations.of(migrator).acknowledge({
      id: "AwsSolutions-L1",
      reason: "The project pins Python 3.12 for every Lambda (AGENTS.md section 6).",
    });

    const schema = new CustomResource(this, "Schema", {
      serviceToken: migrator.functionArn,
      resourceType: "Custom::ShortlistSchema",
      serviceTimeout: Duration.minutes(10),
      properties: {
        ClusterArn: this.cluster.clusterArn,
        SecretArn: this.secretArn,
        Database: databaseName,
        MigrationsHash: migrationsHash(),
      },
    });
    // The writer instance must be up before the Data API answers.
    schema.node.addDependency(this.cluster);
    schema.node.addDependency(role);
  }
}
