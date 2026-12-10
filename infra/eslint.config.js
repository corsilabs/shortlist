// Lint rules for the CDK app: typescript-eslint's strict, type-aware rules everywhere, plus
// eslint-plugin-awscdk's strict rules on construct code, which flag CDK-specific mistakes.
import eslint from "@eslint/js";
import awscdk from "eslint-plugin-awscdk";
import { defineConfig } from "eslint/config";
import tseslint from "typescript-eslint";

export default defineConfig([
  { ignores: ["cdk.out/", "node_modules/"] },
  eslint.configs.recommended,
  ...tseslint.configs.strictTypeChecked,
  {
    languageOptions: {
      parserOptions: {
        projectService: { allowDefaultProject: ["eslint.config.js"] },
        tsconfigRootDir: import.meta.dirname,
      },
    },
  },
  { files: ["bin/**/*.ts", "lib/**/*.ts"], extends: [awscdk.configs.strict] },
  {
    // node:test's describe() and test() return promises that the test runner itself awaits.
    files: ["test/**/*.ts"],
    rules: { "@typescript-eslint/no-floating-promises": "off" },
  },
  { files: ["eslint.config.js"], extends: [tseslint.configs.disableTypeChecked] },
]);
