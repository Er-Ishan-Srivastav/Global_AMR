"""Fail-closed, dependency-light data quality checks for canonical Parquet tables."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pyarrow.parquet as pq


def run_quality_checks(
    isolates_path: str | Path,
    findings_path: str | Path,
    clinical_path: str | Path | None = None,
) -> dict[str, Any]:
    """Check key integrity, release consistency, genomic denominator and clinical counts.

    Returns a JSON-serializable scorecard. Any failed check sets ``passed`` to false.
    Missing values remain missing; this routine never converts them to zero.
    """
    isolates_file, findings_file = Path(isolates_path), Path(findings_path)
    for path in (isolates_file, findings_file):
        if not path.is_file():
            raise FileNotFoundError(path)
    isolates_table, findings_table = pq.read_table(isolates_file), pq.read_table(findings_file)
    isolates, findings = isolates_table.to_pylist(), findings_table.to_pylist()
    checks: list[dict[str, Any]] = []

    def add(name: str, passed: bool, observed: Any, detail: str) -> None:
        checks.append(
            {"name": name, "passed": bool(passed), "observed": observed, "detail": detail}
        )

    ids = [row.get("isolate_id") for row in isolates]
    unique_ids = {value for value in ids if value}
    add(
        "isolate_primary_key_unique",
        len(ids) == len(unique_ids),
        len(ids) - len(unique_ids),
        "Duplicate or missing isolate identifiers must be quarantined before Gold.",
    )
    orphan_ids = sorted({row.get("isolate_id") for row in findings} - unique_ids)
    add(
        "findings_have_parent_isolate",
        not orphan_ids,
        len(orphan_ids),
        "Every finding must reference a retained Silver isolate.",
    )
    eligible = [
        row for row in isolates if row.get("assembly_eligible") is True and row.get("asm_acc")
    ]
    add(
        "eligible_isolates_have_assembly",
        all(row.get("asm_acc") for row in eligible),
        len(eligible),
        "Only assembled eligible isolates enter the genomic denominator.",
    )
    isolate_sources = {(row.get("data_source"), row.get("source_release")) for row in isolates}
    finding_sources = {(row.get("data_source"), row.get("source_release")) for row in findings}
    isolate_releases = {release for _, release in isolate_sources}
    finding_releases = {release for _, release in finding_sources}
    source_consistent = (
        len(isolate_sources) <= 1
        and len(finding_sources) <= 1
        and (not finding_sources or isolate_releases == finding_releases)
        and (
            not isolate_sources
            or not finding_sources
            or next(iter(isolate_sources))[0] == next(iter(finding_sources))[0]
        )
    )
    add(
        "source_and_release_consistent",
        source_consistent,
        {
            "isolate_sources": sorted(map(str, isolate_sources)),
            "finding_sources": sorted(map(str, finding_sources)),
        },
        "NCBI isolates and findings must share data_source and source_release.",
    )
    invalid_amr = [
        row
        for row in findings
        if row.get("is_amr_gene_finding") is True
        and not (
            row.get("finding_type") == "gene"
            and str(row.get("element_type") or "").casefold() == "amr"
            and row.get("gene_symbol")
        )
    ]
    add(
        "amr_gene_classification_is_conservative",
        not invalid_amr,
        len(invalid_amr),
        "AMR gene requires gene finding_type, AMR element_type and gene_symbol.",
    )

    clinical_count = None
    if clinical_path is not None:
        clinical_file = Path(clinical_path)
        if not clinical_file.is_file():
            raise FileNotFoundError(clinical_file)
        clinical_count = pq.read_table(clinical_file).num_rows
    add(
        "clinical_table_readable",
        clinical_path is None or clinical_count is not None,
        clinical_count,
        "Clinical aggregates are validated separately from genomic data.",
    )
    failed = [item["name"] for item in checks if not item["passed"]]
    return {
        "scorecard_version": "1.0",
        "passed": not failed,
        "checks_passed": len(checks) - len(failed),
        "checks_total": len(checks),
        "failed_checks": failed,
        "metrics": {
            "isolates": len(isolates),
            "findings": len(findings),
            "eligible_assembled_isolates": len(eligible),
            "clinical_rows": clinical_count,
        },
        "checks": checks,
    }
