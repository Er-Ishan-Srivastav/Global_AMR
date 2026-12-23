# Two-Branch Repository Workflow

## Long-lived branches

The remote repository maintains exactly two branches:
- **main** — reviewed release baseline only.
- **develop** — shared integration branch for all team work.

No permanent feature, audit, hotfix or experiment branches are retained remotely.

## Collaboration

Contributors may use local-only topic branches or separate worktrees, but must not push them to origin. Integrate reviewed work into the shared develop branch using small, workstream-scoped commits. Sync before pushing and avoid overlapping files. Commit prefixes: feat(p2), fix(p4), docs(p1), chore(p6).

Example shared-branch workflow:

~~~bash
git switch develop
git pull --ff-only origin develop
# Work on the assigned files; obtain paired review.
git add <workstream-files>
git commit -m "feat(p2): add GLASS source profile"
git pull --rebase origin develop
git push origin develop
~~~

## Reviews and protection

Review pairs: P2↔P3, P4↔P5, P1↔P6. High-risk contract, scientific-semantics, security and release changes require paired review before integration. Protect main from direct pushes and force pushes; require green CI and release-owner approval. Keep develop writable by project contributors to preserve the two-branch model.

## Release flow

Promote develop to main through a release PR only after required CI, contract, provenance, DQ and workstream sign-offs pass. Update release notes and Stage Iteration Log, then tag S0, CP1, CP2, CP3 or v1.0.

## Trade-off

Exactly two remote branches means no remote PR isolation for parallel features. Use local topic branches/worktrees, paired review and disciplined integration. If remote feature PRs become mandatory, explicitly revisit the two-branch requirement rather than silently adding branches.