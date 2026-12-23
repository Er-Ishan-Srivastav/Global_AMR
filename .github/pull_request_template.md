## Purpose
Issue / task:
Workstream (P1–P6):
Contributor:
Reviewer:
Source branch:
Target branch: `develop` for feature work; `main` only from `develop`.

## Scope and contracts
- Modules/files changed:
- Input contract and grain:
- Output contract and grain:
- Schema / migration impact:
- Downstream consumers:

## Validation evidence
- [ ] Ruff / formatting checks passed
- [ ] Unit tests passed
- [ ] Contract tests passed for changed schemas
- [ ] Relevant integration / mock-pipeline checks passed
- [ ] Frontend typecheck/build passed (if applicable)
- [ ] CI is green
- [ ] Reviewer has inspected the diff and evidence

## Data, scientific and security safeguards
- [ ] No secrets, credentials, PHI, raw restricted datasets or generated Parquet committed
- [ ] Null means unavailable; zero means measured zero
- [ ] Clinical, AMC, genomic and hospital grains/denominators remain separate
- [ ] Genomic denominator includes all eligible assembled isolates, including zero-hit isolates
- [ ] No inference of transmission from gene sharing / contig co-occurrence
- [ ] No forecasting, wastewater, diagnosis, prescribing or out-of-scope feature introduced
- [ ] No machine-specific paths or untracked generated artifacts

## Integration readiness
- [ ] Feature branch is based on current `develop`
- [ ] No direct commit to `main` or `develop`
- [ ] Breaking changes and follow-up work documented
- [ ] PR is scoped to one coherent workstream
- [ ] Merge target is correct

## Notes / known limitations
