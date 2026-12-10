# Security

## Reporting a problem

Please report a suspected vulnerability privately through GitHub: open the repository's
**Security** tab and choose **Report a vulnerability**. Do not open a public issue for it.

This is a one-person project. Expect a first reply within a week.

## What this project treats as a security matter

- Anything that lets text from a job posting or an inbound email change what the system does
  (prompt injection). All outside text is untrusted (`AGENTS.md` rule 7).
- Anything that lets a model write a fact onto a resume without a fact ID that code has checked
  (rules 4 and 5).
- Anything that lets a file be downloaded or an application proceed without a person's approval
  of that exact content (rules 3 and 8).
- Leaks of personal data or credentials. Real fact sheets, profiles and rendered resumes never
  belong in this repository (rule 10), and secrets live only in AWS Secrets Manager.

## Safeguards in the repository

- Secret scanning with push protection, dependency alerts and code scanning are enabled.
- Continuous integration runs with a read-only token and actions pinned to a commit.
- Changes reach `main` only through a pull request that passes every check.
