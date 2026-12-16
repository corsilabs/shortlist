/**
 * Settings shared by every stack. Each one is a decision recorded in docs/decisions.md;
 * change the decision there in the same pull request as the value here.
 */
export const config = {
  /** D33: every stack deploys to US East (Ohio). */
  region: "us-east-2",
  /**
   * D31: the public repository whose GitHub Actions workflows may deploy. GitHub puts the
   * owner's and repository's permanent numeric IDs in its tokens ("immutable subject"), so a
   * deleted and re-created repository of the same name cannot impersonate this one. Read them
   * with `gh api repos/corsilabs/shortlist/actions/oidc/customization/sub`.
   */
  github: { owner: "corsilabs", ownerId: 245055430, repo: "shortlist", repoId: 1491527764 },
  /**
   * D32: the GitHub environment a deploy job must name. The environment requires the owner's
   * approval and accepts only the main branch, so its token proves both.
   */
  deployEnvironment: "production",
  /** CDK's default bootstrap qualifier. It is part of the bootstrap role names. */
  bootstrapQualifier: "hnb659fds",
  /**
   * Monthly cost alarm for the whole account, in US dollars. The estimate is $16–47 a month
   * (docs/architecture.md §10, us-east-2 prices checked 2026-12-14).
   */
  monthlyBudgetUsd: 50,
  /**
   * D39, the first line of the $50 limit: the most screening and scoring may spend in a
   * calendar month (UTC). The scoring Lambda counts each call's cost from its tokens and
   * stops at this line; the poll stops queueing. $15 is left for the rest of the account
   * (about $3 a month) and for spend AWS has not billed yet.
   */
  scoringMonthlyLimitUsd: 35,
  /**
   * D39, the second line: at this much actual spend in the month, AWS Budgets attaches a
   * policy to both intake roles that denies every Bedrock call and every queue send. It
   * stays until reversed by hand. AWS bills hours late, so this backs up the first line.
   */
  budgetShutoffUsd: 45,
  /**
   * D35: prompt-attack filter strength. HIGH blocks the most; if live postings show false
   * positives, lower it here and record the evidence in docs/decisions.md.
   */
  promptAttackStrength: "HIGH",
  /** D6, D36: the database and its documents bucket. */
  data: {
    databaseName: "shortlist",
    /** Two zones for the database subnet group, which Aurora requires even for one writer. */
    availabilityZones: ["us-east-2a", "us-east-2b"],
    /** The most the database may scale to while awake: 2 ACU is at most $0.24 an hour. */
    maxCapacityAcu: 2,
  },
  /**
   * D37: whether the 6-hourly intake schedule fires. Off until the handlers' adapters (the
   * Data API store, the Bedrock model, the S3 loader) are wired: until then the deployed
   * handlers refuse to run, and every run would only raise the error alarm.
   */
  intakeScheduleEnabled: false,
  /**
   * D2, D35, D38: the Bedrock model ID the scorer calls, a `global.` inference profile
   * (about 9% cheaper than `us.`). Sonnet 4.6 until AWS opens the 5.x models to this
   * account: the Haiku 5.5 quota is 0 and the increase was refused on 2026-12-16. Back to
   * `global.anthropic.claude-haiku-5-5` once it is granted. IntakeStack derives the IAM
   * resources from it, so it must start with `global.`.
   */
  scoringModelId: "global.anthropic.claude-sonnet-4-6",
} as const;
