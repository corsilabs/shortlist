import { createHash } from "node:crypto";
import { CfnOutput, Stack, type StackProps } from "aws-cdk-lib";
import { CfnGuardrail, CfnGuardrailVersion } from "aws-cdk-lib/aws-bedrock";
import type { Construct } from "constructs";

/** The cross-Region guardrail profile the Standard tier routes through (D35). */
export const GUARDRAIL_PROFILE_ID = "us.guardrail.v1:0";
/**
 * The Regions `us.guardrail.v1:0` may route a check to from us-east-2. A caller of
 * ApplyGuardrail needs permission on the profile in each of them (AWS documentation,
 * "Supported Regions for cross-Region guardrail inference", checked 2026-12-14).
 */
export const GUARDRAIL_PROFILE_REGIONS = ["us-east-1", "us-east-2", "us-west-2"] as const;

/** How sensitive the prompt-attack filter is. HIGH blocks at low, medium and high confidence. */
export type FilterStrength = "LOW" | "MEDIUM" | "HIGH";

export interface GuardrailStackProps extends StackProps {
  /** Prompt-attack filter strength on input. Calibrated on live postings (D35). */
  readonly promptAttackStrength: FilterStrength;
}

/**
 * The prompt-injection screen every posting passes before a model reads it (rule 7, D35).
 *
 * One filter: prompt attack, on input, blocking. Its Standard tier detects more reliably than
 * Classic and requires a cross-Region guardrail profile; `us.guardrail.v1:0` routes within the
 * United States. The tier is set in code on every deploy: an update without it falls back to
 * Classic.
 *
 * The guardrail costs nothing while unused; each check is billed per 1,000 characters.
 *
 * Callers use the published version, never DRAFT, so a change here cannot alter the screen
 * until it is deployed. The version's description carries a hash of the configuration, so any
 * change replaces it with a new published version.
 */
export class GuardrailStack extends Stack {
  /** The guardrail. Its ID is what callers pass to ApplyGuardrail. */
  public readonly guardrail: CfnGuardrail;
  /** The published version callers use. */
  public readonly version: CfnGuardrailVersion;

  constructor(scope: Construct, id: string, props: GuardrailStackProps) {
    super(scope, id, props);

    const contentPolicyConfig: CfnGuardrail.ContentPolicyConfigProperty = {
      contentFiltersTierConfig: { tierName: "STANDARD" },
      filtersConfig: [
        {
          type: "PROMPT_ATTACK",
          inputEnabled: true,
          inputStrength: props.promptAttackStrength,
          inputAction: "BLOCK",
          inputModalities: ["TEXT"],
          // The prompt-attack filter applies to input only; AWS requires NONE for output.
          outputStrength: "NONE",
          outputEnabled: false,
        },
      ],
    };

    this.guardrail = new CfnGuardrail(this, "PostingScreen", {
      name: "shortlist-posting-screen",
      description: "Prompt-attack screen for job postings and inbound email (rule 7, D35)",
      blockedInputMessaging: "Blocked: this text looks like a prompt attack.",
      blockedOutputsMessaging: "Blocked.",
      contentPolicyConfig,
      crossRegionConfig: {
        guardrailProfileArn: `arn:aws:bedrock:${this.region}:${this.account}:guardrail-profile/${GUARDRAIL_PROFILE_ID}`,
      },
    });

    const fingerprint = createHash("sha256")
      .update(JSON.stringify(contentPolicyConfig))
      .digest("hex")
      .slice(0, 12);
    this.version = new CfnGuardrailVersion(this, "PostingScreenVersion", {
      guardrailIdentifier: this.guardrail.attrGuardrailId,
      description: `Published by CDK; configuration ${fingerprint}`,
    });

    new CfnOutput(this, "GuardrailId", { value: this.guardrail.attrGuardrailId });
    new CfnOutput(this, "GuardrailVersion", { value: this.version.attrVersion });
  }
}
