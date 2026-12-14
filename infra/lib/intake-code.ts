import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { cpSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { AssetHashType, type BundlingOptions, type ILocalBundling } from "aws-cdk-lib";
import { type AssetCode, Code, Runtime } from "aws-cdk-lib/aws-lambda";

/** The repository's Python source tree. */
export const PYTHON_SOURCE = fileURLToPath(new URL("../../src", import.meta.url));
/** The JSON Schemas the fact-sheet loader validates against. */
export const SCHEMA_SOURCE = fileURLToPath(new URL("../../schemas", import.meta.url));
/** The intake Lambdas' third-party packages: the input list and its hash-pinned lock. */
export const LAMBDA_REQUIREMENTS_DIR = fileURLToPath(new URL("../lambda", import.meta.url));
export const LAMBDA_REQUIREMENTS = join(LAMBDA_REQUIREMENTS_DIR, "requirements.txt");

/**
 * The pip command that installs the locked packages. Wheels only, for Lambda's arm64
 * Python 3.12, so the host's own platform and Python version do not matter, and every
 * file must match a hash in the lock. `--no-deps`: the lock already lists every package.
 */
export function pipInstallArgs(requirements: string, target: string): string[] {
  return [
    "-m",
    "pip",
    "install",
    "--quiet",
    "--disable-pip-version-check",
    "--no-input",
    "--no-compile",
    "--no-deps",
    "--require-hashes",
    "--only-binary=:all:",
    "--platform=manylinux2014_aarch64",
    "--implementation=cp",
    "--python-version=3.12",
    `--requirement=${requirements}`,
    `--target=${target}`,
  ];
}

function sourceFiles(dir: string, root: string = dir): string[] {
  return readdirSync(dir)
    .filter((name) => name !== "__pycache__" && !name.endsWith(".pyc"))
    .flatMap((name) => {
      const path = join(dir, name);
      return statSync(path).isDirectory() ? sourceFiles(path, root) : [relative(root, path)];
    })
    .sort();
}

/**
 * A fingerprint of everything the bundle is built from: the lock, the `shortlist` package,
 * the schemas and the pip command. A change to any of them is a new asset and a new deploy
 * of both Lambdas; nothing else is.
 */
export function intakeCodeHash(
  source: string = PYTHON_SOURCE,
  schemas: string = SCHEMA_SOURCE,
  requirements: string = LAMBDA_REQUIREMENTS,
): string {
  const hash = createHash("sha256");
  const add = (label: string, bytes: Buffer | string) =>
    hash.update(label).update("\0").update(bytes).update("\0");
  add("pip", pipInstallArgs("requirements.txt", "out").join(" "));
  add("requirements.txt", readFileSync(requirements));
  for (const file of sourceFiles(join(source, "shortlist"))) {
    add(`shortlist/${file}`, readFileSync(join(source, "shortlist", file)));
  }
  for (const file of sourceFiles(schemas)) {
    add(`schemas/${file}`, readFileSync(join(schemas, file)));
  }
  return hash.digest("hex");
}

/** Copies the package and schemas into the bundle, leaving out bytecode caches. */
function copySource(outputDir: string): void {
  const skipCaches = (path: string) => !path.includes("__pycache__") && !path.endsWith(".pyc");
  cpSync(join(PYTHON_SOURCE, "shortlist"), join(outputDir, "shortlist"), {
    recursive: true,
    filter: skipCaches,
  });
  cpSync(SCHEMA_SOURCE, join(outputDir, "schemas"), { recursive: true });
}

/** The oldest pip trusted to resolve wheels for another platform and Python version. */
const MIN_PIP_MAJOR = 23;

/** The first host Python whose pip is new enough, or undefined. */
function hostPython(): string | undefined {
  for (const python of ["python3.12", "python3"]) {
    const probe = spawnSync(python, ["-m", "pip", "--version"], { encoding: "utf-8" });
    const major = /^pip (\d+)\./.exec(probe.status === 0 ? probe.stdout : "")?.[1];
    if (major !== undefined && Number(major) >= MIN_PIP_MAJOR) {
      return python;
    }
  }
  return undefined;
}

/** Runs pip on the host when a recent one is there; CDK falls back to Docker when not. */
const localBundling: ILocalBundling = {
  tryBundle(outputDir: string): boolean {
    const python = hostPython();
    if (python === undefined) {
      return false;
    }
    const install = spawnSync(python, pipInstallArgs(LAMBDA_REQUIREMENTS, outputDir), {
      stdio: ["ignore", "inherit", "inherit"],
    });
    if (install.status !== 0) {
      throw new Error(`pip install for the intake Lambdas failed (exit ${String(install.status)})`);
    }
    copySource(outputDir);
    return true;
  },
};

/**
 * The code both intake Lambdas run (D37): the `shortlist` package, the JSON Schemas, and
 * the packages in `infra/lambda/requirements.txt`, installed for arm64 Python 3.12 from a
 * lock with hashes, so every synth bundles the same bytes. boto3 is in the lock, so the
 * Lambdas do not depend on the runtime's copy.
 *
 * The asset's source is `src/` (as in DataStack). Only `shortlist/` is copied from it; the
 * schemas and the lock come in through the local bundler or the Docker volume.
 */
export function intakeCode(): AssetCode {
  const bundling: BundlingOptions = {
    image: Runtime.PYTHON_3_12.bundlingImage,
    local: localBundling,
    volumes: [
      { hostPath: LAMBDA_REQUIREMENTS_DIR, containerPath: "/requirements" },
      { hostPath: SCHEMA_SOURCE, containerPath: "/schemas" },
    ],
    command: [
      "bash",
      "-c",
      [
        `python3 ${pipInstallArgs("/requirements/requirements.txt", "/asset-output").join(" ")}`,
        "cp -r /asset-input/shortlist /asset-output/shortlist",
        "cp -r /schemas /asset-output/schemas",
        "find /asset-output/shortlist -name __pycache__ -prune -exec rm -rf {} +",
      ].join(" && "),
    ],
  };
  return Code.fromAsset(PYTHON_SOURCE, {
    assetHashType: AssetHashType.CUSTOM,
    assetHash: intakeCodeHash(),
    bundling,
  });
}
