# Global AMR — Phase 0 Freeze and Wave 1 Authorization

**Decision date:** 2026-12-29  
**Decision:** **PHASE 0 FROZEN — GO FOR WAVE 1 IMPLEMENTATION**  
**Scope:** Baseline architecture, local engineering infrastructure, security controls, data contracts, validation foundations, CI and repository governance.

## Decision

The Phase 0 baseline is accepted as sufficient to begin Wave 1 implementation. Phase 0 is frozen against routine scope expansion. The team may proceed with Wave 1 engineering using the established architecture and repository workflow.

This decision means the development foundation is ready. It does **not** mean the Global AMR platform is complete, production-deployed or approved for clinical/public operational use.

## Accepted Phase 0 baseline

The accepted baseline includes:

1. Open-source architecture and reproducible Python 3.11 / Java 17 / Node 22 development runtime.
2. Docker Compose profiles for the core platform and optional services.
3. SeaweedFS S3 + Iceberg REST storage foundation.
4. Locally recorded Spark 3.5 -> Iceberg v2 write/commit/restart-persistence verification.
5. Local least-privilege storage identities and baseline security safeguards.
6. Canonical data contracts, validation and quarantine foundations.
7. Unit/contract test suites and backend/frontend CI quality gates.
8. Repository integration/release workflow using develop and main.

Detailed evidence and limitations are maintained in [PHASE0_ACCEPTANCE_EVIDENCE.md](PHASE0_ACCEPTANCE_EVIDENCE.md).

## Governance qualifications retained

- PR #14, PR #16 and PR #23 have no submitted human review records in the audit evidence. No reviewer approval is inferred. This gap is documented, not represented as reviewer approval.
- Green CI and branch-policy evidence is recorded for the verified develop integration commit. No separate post-merge workflow run was returned for the final main merge commit.
- Contributor branch cleanup remains outstanding. The current audit found stale branches and six contributor branches diverged from main; verify each branch against current develop before deletion or reset.
- Future pull requests must complete their validation and safeguard checklists. Active rulesets currently require zero human approvals; administrator action is required before the documented one-approval policy is enforced. This freeze record does not waive normal review controls.

These qualifications do not block the start of Wave 1, but remain visible for auditability.

## Wave 1 entry conditions

Wave 1 work must:

- Use scoped feature branches based on current develop.
- Target develop for integration; promote to main through the release process.
- Preserve the approved source-grain, denominator, provenance and scientific safeguards.
- Keep synthetic fixtures clearly separated from real-source releases.
- Add tests and update contracts/documentation with each relevant implementation change.
- Keep paid services and paid API credentials out of the required baseline unless separately approved.

## Explicit exclusions from Phase 0

The following remain Wave 1 or later production-release work:

- Full real-source GLASS/EARS-Net/NCBI/CARD/ARO/WHONET reconciliation.
- Complete Bronze -> Silver -> Quarantine ingestion for all intended sources.
- Seven production Gold dbt marts and Great Expectations checkpoints.
- Reliability/anomaly engine and held-out benchmark.
- Live Hugging Face publication and public API/frontend deployment.
- Production security, performance, disaster-recovery and operational acceptance.

## Freeze rule

Phase 0 should only be reopened for a material defect in the accepted baseline, a security issue, a broken contract or a demonstrated architectural blocker. New platform capabilities belong in Wave 1 and must not be added retrospectively to Phase 0.

**Final disposition:** Phase 0 baseline accepted as sufficient; Phase 0 frozen; Wave 1 implementation authorized.
\n\n## Current repository baseline (2026-12-29)\n\n- `develop`: `aa3e909d2c4a9bfd344c99a1142bea24fbed6d8a`.\n- `main`: `9095699db7ed2ae31df0e0aed081f70ed06a45671`.\n- PR #23 is the latest release promotion.\n- CI run `52480575421` and branch-policy run `52480575378` passed on the develop PR head.\n