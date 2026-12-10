/**
 * Settings shared by every stack. Each one is a decision recorded in docs/decisions.md;
 * change the decision there in the same pull request as the value here.
 */
export const config = {
  /** D33: every stack deploys to US East (Ohio). */
  region: "us-east-2",
  /** D31: the public repository whose GitHub Actions workflows may deploy. */
  github: { owner: "corsilabs", repo: "shortlist" },
  /**
   * D32: the GitHub environment a deploy job must name. The environment requires the owner's
   * approval and accepts only the main branch, so its token proves both.
   */
  deployEnvironment: "production",
  /** CDK's default bootstrap qualifier. It is part of the bootstrap role names. */
  bootstrapQualifier: "hnb659fds",
  /** Monthly cost alarm for the whole account, in US dollars. The estimate is $15–45. */
  monthlyBudgetUsd: 50,
} as const;
