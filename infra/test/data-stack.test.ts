/**
 * Tests for DataStack. They read the synthesized template, so they run offline.
 *
 * The key policy is the control that keeps pull requests' read-only `cdk diff` away from the
 * data (D32), so it is pinned exactly. So are the database settings that decide cost (pause
 * at 0 ACU, the capacity cap, no proxy, no NAT) and the migration Lambda's permissions.
 */
import assert from "node:assert/strict";
import { mkdtempSync, readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, relative } from "node:path";
import { describe, test } from "node:test";
import { App, Validations } from "aws-cdk-lib";
import { Match, Template } from "aws-cdk-lib/assertions";
import { AwsSolutionsChecks } from "cdk-nag";
import { config } from "../lib/config.js";
import { CRYPTO_ACTIONS, DataStack, migrationsHash } from "../lib/data-stack.js";
import { DIFF_ROLE_NAME } from "../lib/deploy-access-stack.js";

const ACCOUNT = "111111111111";
/** The feature flags `cdk synth` uses, so these tests see the template that deploys. */
const CONTEXT = (
  JSON.parse(readFileSync(new URL("../cdk.json", import.meta.url), "utf-8")) as {
    context: Record<string, unknown>;
  }
).context;

type Json = Record<string, unknown>;

function build(app: App): DataStack {
  return new DataStack(app, "Data", {
    env: { account: ACCOUNT, region: config.region },
    databaseName: config.data.databaseName,
    availabilityZones: config.data.availabilityZones,
    maxCapacityAcu: config.data.maxCapacityAcu,
    diffRoleName: DIFF_ROLE_NAME,
    bootstrapQualifier: config.bootstrapQualifier,
  });
}

const app = new App({ context: CONTEXT });
const stack = build(app);
const template = Template.fromStack(stack);

function only(type: string): { id: string; resource: Json; props: Json } {
  const found = Object.entries(template.findResources(type));
  assert.equal(found.length, 1, `expected exactly one ${type}`);
  const [id, resource] = found[0] as [string, Json];
  return { id, resource, props: resource["Properties"] as Json };
}

function logicalId(type: string): string {
  return only(type).id;
}

/** The one resource of a type whose properties match; CDK adds its own Lambda and role. */
function find(type: string, properties: Json): { id: string; props: Json } {
  const found = Object.entries(template.findResources(type, { Properties: properties }));
  assert.equal(found.length, 1, `expected exactly one matching ${type}`);
  const [id, resource] = found[0] as [string, Json];
  return { id, props: resource["Properties"] as Json };
}

describe("data key", () => {
  const key = only("AWS::KMS::Key");
  const statements = (key.props["KeyPolicy"] as Json)["Statement"] as Json[];

  test("rotates, and outlives the stack", () => {
    assert.equal(key.props["EnableKeyRotation"], true);
    assert.equal(key.resource["DeletionPolicy"], "Retain");
    assert.equal(key.resource["UpdateReplacePolicy"], "Retain");
  });

  test("allows only the account itself, which delegates to IAM policies", () => {
    const allows = statements.filter((s) => s["Effect"] === "Allow");
    assert.deepEqual(allows, [
      {
        Action: "kms:*",
        Effect: "Allow",
        Principal: { AWS: `arn:aws:iam::${ACCOUNT}:root` },
        Resource: "*",
      },
    ]);
  });

  test("denies the read-only diff and lookup roles every cryptographic action", () => {
    const denies = statements.filter((s) => s["Effect"] === "Deny");
    assert.deepEqual(denies, [
      {
        Sid: "DenyReadOnlyRoles",
        Effect: "Deny",
        Principal: { AWS: "*" },
        Action: [...CRYPTO_ACTIONS].sort(),
        Resource: "*",
        Condition: {
          ArnEquals: {
            "aws:PrincipalArn": [
              `arn:aws:iam::${ACCOUNT}:role/shortlist-github-diff`,
              `arn:aws:iam::${ACCOUNT}:role/cdk-hnb659fds-lookup-role-${ACCOUNT}-us-east-2`,
            ],
          },
        },
      },
    ]);
    assert.ok(CRYPTO_ACTIONS.includes("kms:Decrypt"));
    assert.equal(DIFF_ROLE_NAME, "shortlist-github-diff");
  });

  test("has a readable alias", () => {
    template.hasResourceProperties("AWS::KMS::Alias", { AliasName: "alias/shortlist-data" });
  });
});

describe("documents bucket", () => {
  const buckets = template.findResources("AWS::S3::Bucket", {
    Properties: { VersioningConfiguration: { Status: "Enabled" } },
  });
  const [id, documents] = Object.entries(buckets)[0] as [string, Json];
  const props = documents["Properties"] as Json;

  test("is the only versioned bucket, and outlives the stack", () => {
    assert.equal(Object.keys(buckets).length, 1);
    assert.equal(documents["DeletionPolicy"], "Retain");
  });

  test("is encrypted with the data key, with an S3 bucket key", () => {
    assert.deepEqual(props["BucketEncryption"], {
      ServerSideEncryptionConfiguration: [
        {
          BucketKeyEnabled: true,
          ServerSideEncryptionByDefault: {
            KMSMasterKeyID: { "Fn::GetAtt": [logicalId("AWS::KMS::Key"), "Arn"] },
            SSEAlgorithm: "aws:kms",
          },
        },
      ],
    });
  });

  test("blocks all public access and writes access logs", () => {
    assert.deepEqual(props["PublicAccessBlockConfiguration"], {
      BlockPublicAcls: true,
      BlockPublicPolicy: true,
      IgnorePublicAcls: true,
      RestrictPublicBuckets: true,
    });
    assert.ok(props["LoggingConfiguration"]);
  });

  test("refuses requests without TLS 1.2", () => {
    template.hasResourceProperties("AWS::S3::BucketPolicy", {
      Bucket: { Ref: id },
      PolicyDocument: {
        Statement: Match.arrayWith([
          Match.objectLike({
            Effect: "Deny",
            Condition: { Bool: { "aws:SecureTransport": "false" } },
          }),
          Match.objectLike({
            Effect: "Deny",
            Condition: { NumericLessThan: { "s3:TlsVersion": 1.2 } },
          }),
        ]),
      },
    });
  });
});

describe("database", () => {
  const cluster = only("AWS::RDS::DBCluster");

  test("is Aurora PostgreSQL 16 Serverless v2 that pauses at 0 ACU and is capped", () => {
    assert.equal(cluster.props["Engine"], "aurora-postgresql");
    assert.match(String(cluster.props["EngineVersion"]), /^16\.\d+$/);
    assert.deepEqual(cluster.props["ServerlessV2ScalingConfiguration"], {
      MinCapacity: 0,
      MaxCapacity: config.data.maxCapacityAcu,
      SecondsUntilAutoPause: 300,
    });
    assert.equal(config.data.maxCapacityAcu, 2);
    assert.equal(cluster.props["StorageType"], "aurora");
  });

  test("has the Data API on, and no proxy to hold it awake", () => {
    assert.equal(cluster.props["EnableHttpEndpoint"], true);
    template.resourceCountIs("AWS::RDS::DBProxy", 0);
  });

  test("has one serverless writer, not publicly accessible", () => {
    const writer = only("AWS::RDS::DBInstance");
    assert.equal(writer.props["DBInstanceClass"], "db.serverless");
    assert.equal(writer.props["PubliclyAccessible"], false);
  });

  test("encrypts storage and the RDS-managed master secret with the data key", () => {
    const keyArn = { "Fn::GetAtt": [logicalId("AWS::KMS::Key"), "Arn"] };
    assert.equal(cluster.props["StorageEncrypted"], true);
    assert.deepEqual(cluster.props["KmsKeyId"], keyArn);
    assert.equal(cluster.props["ManageMasterUserPassword"], true);
    assert.deepEqual(cluster.props["MasterUserSecret"], { KmsKeyId: keyArn });
    assert.equal(cluster.props["MasterUserPassword"], undefined);
    template.resourceCountIs("AWS::SecretsManager::Secret", 0);
  });

  test("is protected from deletion and kept as a snapshot", () => {
    assert.equal(cluster.props["DeletionProtection"], true);
    assert.equal(cluster.resource["DeletionPolicy"], "Snapshot");
    assert.equal(cluster.props["BackupRetentionPeriod"], 7);
  });

  test("sits in isolated subnets with no gateway and no inbound rule", () => {
    template.resourceCountIs("AWS::EC2::NatGateway", 0);
    template.resourceCountIs("AWS::EC2::InternetGateway", 0);
    template.resourceCountIs("AWS::EC2::SecurityGroupIngress", 0);
    const groups = Object.values(template.findResources("AWS::EC2::SecurityGroup"));
    assert.equal(groups.length, 1);
    assert.equal(((groups[0] as Json)["Properties"] as Json)["SecurityGroupIngress"], undefined);
    template.resourceCountIs("AWS::EC2::FlowLog", 1);
  });
});

describe("schema migrations", () => {
  const migrator = find("AWS::Lambda::Function", {
    Handler: "shortlist.migrations.custom_resource.on_event",
  });

  test("run as a custom resource after the writer is up, keyed on the migration files", () => {
    const [schemaId, schema] = Object.entries(
      template.findResources("Custom::ShortlistSchema"),
    )[0] as [string, Json];
    assert.equal(schemaId, "Schema");
    const props = schema["Properties"] as Json;
    assert.equal(props["MigrationsHash"], migrationsHash());
    assert.equal(props["Database"], config.data.databaseName);
    assert.deepEqual(props["SecretArn"], {
      "Fn::GetAtt": [logicalId("AWS::RDS::DBCluster"), "MasterUserSecret.SecretArn"],
    });
    assert.ok((schema["DependsOn"] as string[]).includes(logicalId("AWS::RDS::DBInstance")));
  });

  test("the Lambda is Python 3.12 on arm64 with the migrations handler", () => {
    assert.equal(migrator.props["Runtime"], "python3.12");
    assert.deepEqual(migrator.props["Architectures"], ["arm64"]);
    assert.equal(migrator.props["Handler"], "shortlist.migrations.custom_resource.on_event");
    assert.equal(migrator.props["VpcConfig"], undefined);
  });

  test("the Lambda may only use the Data API on this cluster and read its secret", () => {
    const role = find("AWS::IAM::Role", {
      Description: "Applies Shortlist's SQL migrations through the Data API",
    });
    assert.equal(role.props["ManagedPolicyArns"], undefined);
    const policy = only("AWS::IAM::Policy");
    assert.deepEqual(policy.props["Roles"], [{ Ref: role.id }]);
    const clusterId = logicalId("AWS::RDS::DBCluster");
    const logGroupId = ((migrator.props["LoggingConfig"] as Json)["LogGroup"] as Json)["Ref"];
    assert.deepEqual((policy.props["PolicyDocument"] as Json)["Statement"], [
      {
        Sid: "WriteOwnLogs",
        Effect: "Allow",
        Action: ["logs:CreateLogStream", "logs:PutLogEvents"],
        Resource: {
          "Fn::Join": ["", [{ "Fn::GetAtt": [logGroupId, "Arn"] }, ":*"]],
        },
      },
      {
        Sid: "RunMigrations",
        Effect: "Allow",
        Action: [
          "rds-data:BeginTransaction",
          "rds-data:CommitTransaction",
          "rds-data:ExecuteStatement",
          "rds-data:RollbackTransaction",
        ],
        Resource: {
          "Fn::Join": ["", [`arn:aws:rds:us-east-2:${ACCOUNT}:cluster:`, { Ref: clusterId }]],
        },
      },
      {
        Sid: "ReadDatabaseSecret",
        Effect: "Allow",
        Action: "secretsmanager:GetSecretValue",
        Resource: { "Fn::GetAtt": [clusterId, "MasterUserSecret.SecretArn"] },
      },
      {
        Sid: "DecryptDatabaseSecret",
        Effect: "Allow",
        Action: "kms:Decrypt",
        Resource: { "Fn::GetAtt": [logicalId("AWS::KMS::Key"), "Arn"] },
      },
    ]);
  });

  test("the Lambda ships only the migrations package", () => {
    const assembly = app.synth();
    const files = (dir: string, root: string = dir): string[] =>
      readdirSync(dir).flatMap((name) => {
        const path = join(dir, name);
        return statSync(path).isDirectory() ? files(path, root) : [relative(root, path)];
      });
    // Each staged asset is a folder `asset.<hash>` in the cloud assembly.
    const shipped = readdirSync(assembly.directory)
      .filter((name) => name.startsWith("asset."))
      .map((name) => files(join(assembly.directory, name)).sort())
      .filter((list) => list.some((file) => file.startsWith("shortlist/")));
    assert.deepEqual(shipped, [
      [
        "shortlist/__init__.py",
        "shortlist/migrations/__init__.py",
        "shortlist/migrations/custom_resource.py",
        "shortlist/migrations/runner.py",
        "shortlist/migrations/sql/0001_company_boards_and_postings.sql",
        "shortlist/migrations/sql/0002_monthly_spend.sql",
      ],
    ]);
  });

  test("the hash changes when a migration is added or edited", () => {
    const dir = mkdtempSync(join(tmpdir(), "migrations-"));
    writeFileSync(join(dir, "0001_a.sql"), "create table a (id int);");
    const first = migrationsHash(dir);
    writeFileSync(join(dir, "0001_a.sql"), "create table a (id bigint);");
    const edited = migrationsHash(dir);
    writeFileSync(join(dir, "0002_b.sql"), "create table b (id int);");
    const added = migrationsHash(dir);
    assert.equal(new Set([first, edited, added]).size, 3);
  });
});

test("exports what later stacks need", () => {
  const outputs = template.toJSON()["Outputs"] as Json;
  for (const name of [
    "ClusterArn",
    "SecretArn",
    "DatabaseName",
    "DocumentsBucketName",
    "DataKeyArn",
  ]) {
    assert.ok(name in outputs, name);
  }
});

test("cdk-nag reports nothing", () => {
  const checked = new App({ context: CONTEXT });
  build(checked);
  Validations.of(checked).addPlugins(new AwsSolutionsChecks(checked));
  assert.doesNotThrow(() => checked.synth());
});
