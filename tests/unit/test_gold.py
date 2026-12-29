from __future__ import annotations

import csv
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from amr_platform.transforms.gold import build_gold


def _write_parquet(path: Path, rows: list[dict], metadata: dict[str, str]) -> None:
    table = pa.Table.from_pylist(rows)
    table = table.replace_schema_metadata({k.encode(): v.encode() for k, v in metadata.items()})
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, path)


def _clinical(path: Path) -> None:
    fields = [
        "country_name",
        "country_code",
        "year",
        "pathogen",
        "antimicrobial",
        "specimen_group",
        "resistant_count",
        "tested_count",
        "data_source",
        "source_release",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerow(
            dict(
                country_name="India",
                country_code="IND",
                year=2024,
                pathogen="E. coli",
                antimicrobial="Drug A",
                specimen_group="blood",
                resistant_count=4,
                tested_count=10,
                data_source="SYNTHETIC_FIXTURE",
                source_release="who-fixture-1",
            )
        )


def test_gold_uses_all_eligible_isolates_including_zero_hit_isolates(tmp_path: Path) -> None:
    metadata = {"data_source": "SYNTHETIC_FIXTURE", "source_release": "fixture-1"}
    iso = tmp_path / "isolates.parquet"
    findings = tmp_path / "findings.parquet"
    clinical = tmp_path / "clinical.csv"
    output = tmp_path / "gold"
    _clinical(clinical)
    isolates = [
        {
            "isolate_id": "I1",
            "organism_name": "E. coli",
            "country_code": "IND",
            "collection_year": 2024,
            "asm_acc": "GCA_1",
            "assembly_eligible": True,
        },
        {
            "isolate_id": "I2",
            "organism_name": "E. coli",
            "country_code": "IND",
            "collection_year": 2024,
            "asm_acc": "GCA_2",
            "assembly_eligible": True,
        },
        {
            "isolate_id": "I3",
            "organism_name": "E. coli",
            "country_code": "IND",
            "collection_year": 2024,
            "asm_acc": None,
            "assembly_eligible": False,
        },
    ]
    finding_rows = [
        {"isolate_id": "I1", "gene_symbol": "blaEXAMPLE", "is_amr_gene_finding": True},
        {"isolate_id": "I1", "gene_symbol": "blaEXAMPLE", "is_amr_gene_finding": True},
        {"isolate_id": "I3", "gene_symbol": "blaEXAMPLE", "is_amr_gene_finding": True},
    ]
    _write_parquet(iso, isolates, metadata)
    _write_parquet(findings, finding_rows, metadata)

    result = build_gold(clinical, iso, findings, output)
    genomic = pq.read_table(output / "genomic_gene_summary.parquet").to_pylist()
    clinical_rows = pq.read_table(output / "clinical_trend.parquet").to_pylist()

    assert result["eligible_isolates"] == 2
    assert len(genomic) == 1
    assert genomic[0]["detections"] == 1  # distinct isolate, not finding rows
    assert genomic[0]["eligible_isolates"] == 2  # includes zero-hit I2
    assert genomic[0]["detection_rate"] == 0.5
    assert clinical_rows[0]["resistance_pct"] == 40.0
    assert clinical_rows[0]["ci_low"] is not None
    assert 0 <= clinical_rows[0]["ci_low"] <= 100

    coverage = pq.read_table(output / "data_coverage.parquet").to_pylist()
    ncbi_coverage = next(row for row in coverage if row["source_name"] == "NCBI_ISOLATES")
    clinical_coverage = next(row for row in coverage if row["source_name"] == "WHO_GLASS_CLINICAL")
    assert ncbi_coverage["row_count"] == 3
    assert ncbi_coverage["eligible_records"] == 2
    assert ncbi_coverage["eligibility_pct"] == pytest.approx(200 / 3)
    assert ncbi_coverage["missing_geo_pct"] == 0.0
    assert ncbi_coverage["missing_year_pct"] == 0.0
    assert ncbi_coverage["missing_date_pct"] == 100.0
    assert clinical_coverage["missing_date_pct"] is None

    # Gold Parquet metadata must preserve independent source provenance.
    clinical_meta = pq.read_metadata(output / "clinical_trend.parquet").metadata
    genomic_meta = pq.read_metadata(output / "genomic_gene_summary.parquet").metadata
    coverage_meta = pq.read_metadata(output / "data_coverage.parquet").metadata

    assert clinical_meta[b"data_source"] == b"WHO_GLASS"
    assert clinical_meta[b"source_release"] == b"who-fixture-1"
    assert clinical_meta[b"data_status"] == b"synthetic"

    assert genomic_meta[b"data_source"] == b"SYNTHETIC_FIXTURE"
    assert genomic_meta[b"source_release"] == b"fixture-1"
    assert genomic_meta[b"data_status"] == b"synthetic"

    assert coverage_meta[b"data_source"] == b"MULTI_SOURCE"
    assert coverage_meta[b"source_release"] == b"MULTI_SOURCE"
    assert coverage_meta[b"data_status"] == b"synthetic"

    assert "data_source=WHO_GLASS" in clinical_coverage["coverage_note"]
    assert "data_source=SYNTHETIC_FIXTURE" in ncbi_coverage["coverage_note"]


def test_gold_rejects_mismatched_silver_release_metadata(tmp_path: Path) -> None:
    metadata_a = {"data_source": "SYNTHETIC_FIXTURE", "source_release": "a"}
    metadata_b = {"data_source": "SYNTHETIC_FIXTURE", "source_release": "b"}
    iso, findings, clinical = tmp_path / "i.parquet", tmp_path / "f.parquet", tmp_path / "c.csv"
    _clinical(clinical)
    _write_parquet(iso, [], metadata_a)
    _write_parquet(findings, [], metadata_b)
    with pytest.raises(ValueError, match="source_release metadata mismatch"):
        build_gold(clinical, iso, findings, tmp_path / "out")


def test_gold_refuses_to_overwrite_existing_outputs(tmp_path: Path) -> None:
    metadata = {"data_source": "SYNTHETIC_FIXTURE", "source_release": "fixture-1"}
    iso, findings, clinical = tmp_path / "i.parquet", tmp_path / "f.parquet", tmp_path / "c.csv"
    _clinical(clinical)
    _write_parquet(iso, [], metadata)
    _write_parquet(findings, [], metadata)
    output = tmp_path / "out"
    output.mkdir()
    (output / "clinical_trend.parquet").write_bytes(b"existing")
    with pytest.raises(FileExistsError, match="refusing overwrite"):
        build_gold(clinical, iso, findings, output)
