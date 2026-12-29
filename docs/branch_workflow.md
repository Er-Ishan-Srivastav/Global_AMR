# Two-Branch Integration Workflow

## Long-lived branches

The repository maintains exactly two long-lived branches:
- **main** — reviewed release baseline only.
- **develop** — shared integration branch and base for all contributor feature branches.

Temporary remote feature branches are permitted for isolated implementation and review. They are not long-lived branches and must be deleted after their pull request is merged or closed.

## Contributor feature branches

Each contributor works on their own branch, created from the latest `develop`:
- `feature/ishan-srivastav`
- `feature/siddhi-patil`
- `feature/rutik-dhere`
- `feature/kshitij-jaiswal`
- `feature/ankita-hiwale`
- `feature/harshavardhan-dhole`

Do not create feature branches from `main`. Do not push implementation commits directly to `main` or shared `develop`.

## Daily workflow

~~~bash
# First-time setup
git fetch origin
git switch --track origin/feature/<your-name>

# Before starting / resuming work
git fetch origin
git merge origin/develop

# Implement and validate only your assigned scope
git status
git add <your-files>
git commit -m "feat(pX): <short description>"
git push -u origin feature/<your-name>
~~~

Open a pull request from your feature branch into **develop**. Keep the PR scoped to one workstream or coherent change. Resolve conflicts on the feature branch; do not force-push shared branches. After merge, delete the remote feature branch and sync the local branch list.

## Reviews and protection

Review pairs: P2↔P3, P4↔P5, P1↔P6. High-risk contract, scientific-semantics, security and release changes require paired review before integration. Protect `main` from direct pushes and force pushes; require green CI and release-owner approval. Keep `develop` as the integration target for feature PRs.

## Release flow

Promote `develop` to `main` through a release PR only after required CI, contract, provenance, DQ and workstream sign-offs pass. Update release notes and Stage Iteration Log, then tag S0, CP1, CP2, CP3 or v1.0.

## Branch lifecycle

The two-branch rule applies to **long-lived integration/release branches**, not temporary contributor branches. At any point, remote branches should consist of `main`, `develop`, and only active `feature/*` branches. Delete feature branches after merge/closure; do not retain stale audit, chore, hotfix or experiment branches.

## Ownership note

The six branches identify contributors, not P1–P6 workstream assignments. The team lead must confirm and record each member's workstream ownership before implementation begins.\n\n## Audit snapshot — 2026-12-29\n\nThe remote repository still contained stale documentation branches (`feature/team-role-documentation`, `feature/readme-team-ai-context`) and six contributor branches with divergent histories at the audit snapshot. These are not approved long-lived branches. Before deleting or resetting any contributor branch, confirm its commits and working-tree changes have been preserved or integrated. The intended steady state is exactly `main`, `develop`, and only currently active contributor `feature/*` branches. Do not use this snapshot as a current branch inventory after cleanup.\n