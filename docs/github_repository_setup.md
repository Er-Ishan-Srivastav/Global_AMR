# GitHub repository setup (owner/admin action required)

The local Git repository is bootstrapped on `main` with a `develop` branch. Branch protection,
remote repository creation, required-review configuration, Actions enforcement, and milestone
creation are server-side GitHub settings and cannot be activated by a local archive.

## Create and connect the remote

From the prepared repository root, create the remote (or use an existing empty GitHub repository)
and push both initialized branches:

```bash
gh auth login
gh repo create global-amr-surveillance-mvp --private --source=. --remote=origin
git push -u origin main develop
```

Use `--public` instead of `--private` only if the team has explicitly approved a public repository.

## Required branch rules

Create rulesets (or classic branch protection rules) for both `main` and `develop`:

- Require a pull request before merging; block direct pushes and force pushes.
- Require 1 approving review; dismiss stale approvals after new commits.
- Require the `CI / quality-gates` status check and require the branch to be up to date.
- Do not allow deletions. Enforce the rules for administrators as well.
- `develop` is the daily integration target. `main` receives only checkpoint PRs and tags.

Using GitHub CLI (run after creating the remote and authenticating with `gh auth login`):

```bash
OWNER_REPO="$(gh repo view --json nameWithOwner --jq .nameWithOwner)"
for BRANCH in main develop; do
  gh api --method PUT "repos/${OWNER_REPO}/branches/${BRANCH}/protection" \
    --input - <<'JSON'
{
  "required_status_checks": {
    "strict": true,
    "contexts": ["CI / quality-gates"]
  },
  "enforce_admins": true,
  "required_pull_request_reviews": {
    "dismiss_stale_reviews": true,
    "required_approving_review_count": 1
  },
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false
}
JSON
done
```

If GitHub reports a different status-check context on the first workflow run, use the exact
context shown under the PR's Checks tab in the branch rule.

## Create project milestones

Run `scripts/create_github_milestones.sh` after the repository is created. It creates S0 (Day 2),
S1 (Day 4), CP1 (Day 5), CP2 (Day 10), CP3 (Day 13), and v1.0 (Day 15). No due dates are inferred
because the team's Day 0 calendar date must be agreed in the kickoff.

## Repository templates and CI

Verify the remote contains `.github/pull_request_template.md`,
`.github/ISSUE_TEMPLATE/task.md`, and `.github/workflows/ci.yml`. Open a dummy PR to `develop`,
confirm all four CI gates appear, then temporarily break a test to prove a failed check blocks
merging before restoring the test.
