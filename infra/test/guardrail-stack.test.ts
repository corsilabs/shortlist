/**
 * Tests for GuardrailStack. They read the synthesized template, so they run offline.
 *
 * The screen is a control (rule 7), so its settings are pinned: a weaker filter, the Classic
 * tier or a missing published version fails here.
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import { App, Validations } from "aws-cdk-lib";
import { Template } from "aws-cdk-lib/assertions";
import { AwsSolutionsChecks } from "cdk-nag";
import { config } from "../lib/config.js";
import { type FilterStrength, GuardrailStack } from "../lib/guardrail-stack.js";

const ACCOUNT = "111111111111";

type Json = Record<string, unknown>;

function synth(strength: FilterStrength = config.promptAttackStrength): Template {
  const app = new App();
  const stack = new GuardrailStack(app, "Guardrail", {
    env: { account: ACCOUNT, region: config.region },
    promptAttackStrength: strength,
  });
  return Template.fromStack(stack);
}

function only(template: Template, type: string): Json {
  const found = Object.values(template.findResources(type));
  assert.equal(found.length, 1, `expected exactly one ${type}`);
  return (found[0] as Json)["Properties"] as Json;
}

const template = synth();
const guardrail = only(template, "AWS::Bedrock::Guardrail");
const policy = guardrail["ContentPolicyConfig"] as Json;

test("the only filter is prompt attack, on input, blocking, at the configured strength", () => {
  assert.deepEqual(policy["FiltersConfig"], [
    {
      Type: "PROMPT_ATTACK",
      InputEnabled: true,
      InputStrength: "HIGH",
      InputAction: "BLOCK",
      InputModalities: ["TEXT"],
      OutputStrength: "NONE",
      OutputEnabled: false,
    },
  ]);
  assert.equal(config.promptAttackStrength, "HIGH");
});

test("the Standard tier is set explicitly, with a US guardrail profile", () => {
  assert.deepEqual(policy["ContentFiltersTierConfig"], { TierName: "STANDARD" });
  assert.deepEqual(guardrail["CrossRegionConfig"], {
    GuardrailProfileArn: `arn:aws:bedrock:us-east-2:${ACCOUNT}:guardrail-profile/us.guardrail.v1:0`,
  });
});

test("the guardrail has no other policies", () => {
  for (const key of [
    "TopicPolicyConfig",
    "WordPolicyConfig",
    "SensitiveInformationPolicyConfig",
    "ContextualGroundingPolicyConfig",
  ]) {
    assert.equal(guardrail[key], undefined, key);
  }
});

test("a published version is created and exported with the guardrail's ID", () => {
  only(template, "AWS::Bedrock::GuardrailVersion");
  const outputs = template.toJSON()["Outputs"] as Json;
  assert.ok("GuardrailId" in outputs);
  assert.ok("GuardrailVersion" in outputs);
});

test("changing the configuration replaces the published version", () => {
  const description = (t: Template): unknown =>
    only(t, "AWS::Bedrock::GuardrailVersion")["Description"];
  assert.equal(description(synth("HIGH")), description(template));
  assert.notEqual(description(synth("MEDIUM")), description(template));
});

test("cdk-nag reports nothing", () => {
  const app = new App();
  new GuardrailStack(app, "Guardrail", {
    env: { account: ACCOUNT, region: config.region },
    promptAttackStrength: config.promptAttackStrength,
  });
  Validations.of(app).addPlugins(new AwsSolutionsChecks(app));
  assert.doesNotThrow(() => app.synth());
});
