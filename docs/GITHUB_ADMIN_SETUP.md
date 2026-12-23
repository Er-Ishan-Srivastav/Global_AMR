# GitHub Repository Guardrail Setup

This repository contains a CI branch-direction check and review templates. These files are not a substitute for GitHub branch protection: repository administrators must enable the settings below in **Settings → Rules → Rulesets** (preferred) or **Settings → Branches**.

## Required rules for `main`

- Require a pull request before merging.
- Require at least 1 approval; require code-owner review.
- Dismiss stale approvals when new commits are pushed.
- Require approval of the most recent reviewable push where available.
- Require status checks: `branch-policy`, `backend-quality-gates`, `frontend-quality-gates`.
- Require branches to be up to date before merging.
- Require conversation resolution.
- Block force pushes and branch deletion.
- Do not allow bypass, including administrators, except a documented emergency process.

## Required rules for `develop`

- Require a pull request before merging.
- Require at least 1 approval (paired reviewer; owner approval for protected paths via CODEOWNERS).
- Dismiss stale approvals when new commits are pushed.
- Require status checks: `branch-policy`, `backend-quality-gates`, `frontend-quality-gates`.
- Require conversation resolution.
- Block force pushes and branch deletion.
- Allow only `feature/*` PRs to merge into develop; the branch-policy workflow checks this.

## Access model

- Repository owner / project lead: Admin.
- Active contributors: Write (or Maintain only for explicitly delegated maintainers).
- Review-only participants: Triage or Read.
- Never grant Admin to ordinary contributors.
- Do not grant access based on display names alone. Confirm each GitHub username with the person before inviting or changing permission.
- Re-audit collaborators at each milestone and remove access when a person leaves the project.

## Manual verification required

The current GitHub integration cannot read or write the repository's collaborator roster or branch-protection endpoints. Confirm in GitHub UI:
1. Settings → Collaborators and teams: inspect every account and its effective permission.
2. Confirm the six named team members' exact GitHub usernames with them; compare the roster and grant Write only to those active contributors.
3. Settings → Rules → Rulesets: confirm rules are active and target both `main` and `develop`.
4. Confirm the three required check names appear after CI has run on a pull request.
5. Confirm a direct push to `main` is rejected and a feature PR to `main` fails the branch-policy check.

## Important limitation

A GitHub Actions workflow runs on pull requests; it cannot stop a direct push by itself. The required GitHub rules above are the enforcement layer. Until an administrator enables them, both protected-branch settings remain unconfigured.
