# Global AMR — Agent Instructions

## Required context
Before changing code or documentation, read:
1. `README.md` for product intent, scientific guardrails and current status.
2. `docs/PHASE0_ARCHITECTURE_FREEZE.md`, `docs/decisions.md` and `docs/PHASE0_ACCEPTANCE_EVIDENCE.md` for accepted architecture and verified-versus-pending status.
3. `docs/team_workstreams.md`, `docs/P1_P6_TASK_BOARD.md` and `docs/TEAM_QUICKSTART.md` for ownership and hand-offs.
4. Relevant contracts in `contracts/`, the contract index, tests, CI workflows and implementation modules.

## Non-negotiable rules
- Do not infer implementation from roadmap language, scaffolds, mock fixtures or the presence of a module.
- Preserve clinical, AMC, genomic and hospital grains and denominators. Preserve null-versus-zero semantics, provenance, source release and eligibility rules.
- Synthetic fixtures are never surveillance evidence. Never claim real-source validation, benchmark completion, publication, deployment or human review without recorded evidence.
- Do not introduce diagnosis, prescribing, dosing, patient-level PHI, unsupported causal transmission claims, wastewater or future resistance forecasting.
- Do not silently change frozen architecture, contracts, public API behaviour or governance. Record material decisions in `docs/decisions.md` and obtain review.
- Prefer free/open-source and local/self-hosted components. Flag unavoidable costs before adding paid services or API credentials.
- Never commit secrets, raw restricted data, PHI, generated Parquet, machine-specific paths or local environment files.

## Workflow
- Work from a feature branch based on current `develop`; feature PRs target `develop`. Only `develop` is promoted to `main`.
- Keep changes scoped. Add or update tests and documentation with implementation changes.
- Run relevant Ruff, pytest unit/contract, pipeline, Docker Compose and frontend checks. Report exact commands and results; distinguish checks not run.
- Respect CODEOWNERS and paired-review expectations. Do not represent Copilot review as human approval.
- Do not delete or force-update contributor branches without confirming all unique commits and unpushed work are preserved.
- In completion reports, list changed files, evidence, known limitations and follow-up items.
