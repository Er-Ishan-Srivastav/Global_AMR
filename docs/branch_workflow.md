# Branch workflow

Start from an up-to-date `develop` branch and create one bounded work branch:

```bash
git switch develop
git pull --ff-only origin develop
git switch -c feat/p2-glass-adapter
```

Use the agreed prefixes and member/module identifier:

- `feat/p<member>-<module>` — example `feat/p2-glass-adapter`
- `fix/p<member>-<module>` — example `fix/p4-iso3-quarantine`
- `chore/p<member>-<module>` — example `chore/p1-ci-gates`

Open a PR into `develop`, assign the paired reviewer, wait for the required approval and green
`CI / quality-gates`, then merge. Only a release/checkpoint PR moves `develop` to `main`; tag the
approved checkpoint as `S0`, `CP1`, `CP2`, `CP3`, or `v1.0`.
