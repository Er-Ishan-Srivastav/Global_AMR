from __future__ import annotations

import pyarrow.parquet as pq
import pytest

from amr_platform.transforms.bronze import build_bronze
from amr_platform.transforms.silver import build_silver


def _bronze_pair(tmp_path, isolates_csv, findings_csv):
    source = tmp_path / "source"
    source.mkdir()
    isolates = source / "isolates.csv"
    findings = source / "findings.csv"
    isolates.write_text(isolates_csv, encoding="utf-8")
    findings.write_text(findings_csv, encoding="utf-8")
    bronze = tmp_path / "bronze"
    bronze.mkdir()
    build_bronze(
        isolates,
        bronze / "isolates.parquet",
        data_source="SYNTHETIC_FIXTURE",
        source_release="test-release",
    )
    build_bronze(
        findings,
        bronze / "findings.parquet",
        data_source="SYNTHETIC_FIXTURE",
        source_release="test-release",
    )
    return bronze / "isolates.parquet", bronze / "findings.parquet"


def test_silver_normalises_blanks_and_retains_ineligible_isolates(tmp_path):
    isolates, findings = _bronze_pair(
        tmp_path,
        "isolate_id,organism_name,collection_date,collection_year,data_source,source_release,ingested_at,asm_acc\n"
        "ISO_1,Escherichia coli,2024-01-15,2024,SYNTHETIC_FIXTURE,test-release,2026-01-01T00:00:00Z,\n",
        "isolate_id,finding_type,data_source,source_release,ingested_at\n",
    )
    output = tmp_path / "silver"
    result = build_silver(isolates, findings, output)
    rows = pq.read_table(output / "isolates.parquet").to_pylist()
    assert result["isolates"] == 1
    assert result["assembly_eligible_isolates"] == 0
    assert rows[0]["asm_acc"] is None
    assert rows[0]["assembly_eligible"] is False
    assert rows[0]["assembly_eligibility_reason"] == "missing_assembly_accession"
    empty_isolate_quarantine = pq.read_table(output / "quarantine" / "isolates.parquet")
    empty_finding_quarantine = pq.read_table(output / "quarantine" / "amr_findings.parquet")
    assert "_quarantine_reason" in empty_isolate_quarantine.column_names
    assert "_quarantine_reason" in empty_finding_quarantine.column_names
    assert "isolate_id" in empty_isolate_quarantine.column_names
    assert "finding_type" in empty_finding_quarantine.column_names


def test_silver_quarantines_invalid_date_and_orphan_finding(tmp_path):
    isolates, findings = _bronze_pair(
        tmp_path,
        "isolate_id,organism_name,collection_date,collection_year,data_source,source_release,ingested_at\n"
        "ISO_BAD,Escherichia coli,not-a-date,2024,SYNTHETIC_FIXTURE,test-release,2026-01-01T00:00:00Z\n",
        "isolate_id,finding_type,data_source,source_release,ingested_at\n"
        "MISSING,gene,SYNTHETIC_FIXTURE,test-release,2026-01-01T00:00:00Z\n",
    )
    output = tmp_path / "silver"
    result = build_silver(isolates, findings, output)
    iq = pq.read_table(output / "quarantine" / "isolates.parquet").to_pylist()
    fq = pq.read_table(output / "quarantine" / "amr_findings.parquet").to_pylist()
    assert result["quarantined_isolates"] == 1
    assert iq[0]["_quarantine_reason"] == "invalid_date:collection_date"
    assert result["quarantined_findings"] == 1
    assert fq[0]["_quarantine_reason"] == "orphan_or_quarantined_isolate"


def test_silver_rejects_mismatched_bronze_release_metadata(tmp_path):
    isolates, findings = _bronze_pair(
        tmp_path,
        "isolate_id,organism_name,data_source,source_release,ingested_at\n"
        "ISO_1,Escherichia coli,SYNTHETIC_FIXTURE,test-release,2026-01-01T00:00:00Z\n",
        "isolate_id,finding_type,data_source,source_release,ingested_at\n",
    )
    # Rebuild findings with a different release.
    from amr_platform.transforms.bronze import build_bronze

    source = tmp_path / "source" / "findings.csv"
    source.write_text(
        "isolate_id,finding_type,data_source,source_release,ingested_at\n",
        encoding="utf-8",
    )
    build_bronze(
        source,
        tmp_path / "bronze" / "other.parquet",
        data_source="SYNTHETIC_FIXTURE",
        source_release="other-release",
    )
    with pytest.raises(ValueError, match="source_release metadata mismatch"):
        build_silver(isolates, tmp_path / "bronze" / "other.parquet", tmp_path / "silver")
