from __future__ import annotations

import csv
from pathlib import Path

import pytest

from amr_platform.ingestion.glass import normalize_glass_clinical
from amr_platform.ingestion.ncbi import normalize_ncbi_findings, normalize_ncbi_isolates
from amr_platform.ingestion.provenance import record_source_manifest, sha256_file


def test_glass_adapter_skips_dashboard_preamble_and_flags_pct_mismatch(tmp_path: Path):
    raw = tmp_path / "glass_export.csv"
    raw.write_text(
        "WHO GLASS Export\n"
        "Filter: Bloodstream\n"
        "Generated: 2026-12-28\n"
        "Country,Country_ISO3,Year,Pathogen,Antibiotic,Specimen,"
        "Number_Resistant,Number_Tested,Percent_Resistant\n"
        "India,IND,2024,Klebsiella pneumoniae,Meropenem,BLOOD,6088,9888,61.6\n"
        "India,IND,2024,Klebsiella pneumoniae,Cefepime,BLOOD,50,100,90.0\n",
        encoding="utf-8",
    )
    out = tmp_path / "normalized_glass.csv"
    result = normalize_glass_clinical(raw, out, source_release="GLASS-2026-11-30")
    assert result["rows"] == 2
    assert result["header_offset"] == 3
    assert len(result["integrity_warnings"]) == 1

    strict_out = tmp_path / "strict_glass.csv"
    with pytest.raises(ValueError, match="recomputed"):
        normalize_glass_clinical(raw, strict_out, strict_integrity=True)


def test_ncbi_adapters_support_bigquery_microbigge_and_target_acc(tmp_path: Path):
    iso_raw = tmp_path / "bq_isolates.csv"
    iso_raw.write_text(
        "target_acc,biosample_acc,asm_acc,scientific_name,"
        "geo_loc_name,collection_date,isolation_type\n"
        "PDT000123456.1,SAMN12345678,GCA_000123456.1,"
        "Klebsiella pneumoniae,India,2024-05-01,clinical\n",
        encoding="utf-8",
    )
    iso_out = tmp_path / "isolates_norm.csv"
    iso_res = normalize_ncbi_isolates(iso_raw, iso_out, source_release="PDG-2026-12")
    assert iso_res["rows"] == 1
    with iso_out.open(encoding="utf-8", newline="") as handle:
        iso_row = next(csv.DictReader(handle))
    assert iso_row["isolate_id"] == "PDT000123456.1"
    assert iso_row["organism_name"] == "Klebsiella pneumoniae"
    assert iso_row["asm_acc"] == "GCA_000123456.1"

    find_raw = tmp_path / "bq_microbigge.csv"
    find_raw.write_text(
        "target_acc,biosample_acc,asm_acc,contig_acc,start_on_contig,end_on_contig,"
        "type,subtype,scope,element_symbol,class,subclass,method,"
        "pct_coverage_of_reference,pct_identity_to_reference\n"
        "PDT000123456.1,SAMN12345678,GCA_000123456.1,NZ_CP001,100,912,"
        "AMR,AMR,core,blaNDM-1,BETA-LACTAM,CARBAPENEM,EXACTX,100.0,100.0\n"
        "PDT000123456.1,SAMN12345678,GCA_000123456.1,NZ_CP001,1200,1500,"
        "AMR,POINT,core,gyrA_S83I,QUINOLONE,QUINOLONE,POINTX,100.0,99.5\n",
        encoding="utf-8",
    )
    find_out = tmp_path / "findings_norm.csv"
    find_res = normalize_ncbi_findings(find_raw, find_out, source_release="PDG-2026-12")
    assert find_res["rows"] == 2
    with find_out.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[0]["isolate_id"] == "PDT000123456.1"
    assert rows[0]["finding_type"] == "gene"
    assert rows[0]["element_type"] == "AMR"
    assert rows[0]["drug_class"] == "BETA-LACTAM"
    assert rows[0]["drug_subclass"] == "CARBAPENEM"
    assert rows[0]["contig_start"] == "100"
    assert rows[0]["contig_stop"] == "912"
    assert rows[1]["finding_type"] == "mutation"


def test_record_source_manifest_writes_and_deduplicates_sha256(tmp_path: Path):
    raw = tmp_path / "sample.csv"
    raw.write_text("col\n1\n", encoding="utf-8")
    manifest = tmp_path / "source_manifest.csv"

    first = record_source_manifest(
        manifest,
        source_id="who_glass_2024",
        source_url="https://data.who.int/dashboards/amr",
        release_version="2026-11-30",
        licence="CC BY 4.0",
        raw_file=raw,
        row_count=1,
    )
    second = record_source_manifest(
        manifest,
        source_id="who_glass_2024",
        source_url="https://data.who.int/dashboards/amr",
        release_version="2026-11-30",
        licence="CC BY 4.0",
        raw_file=raw,
        row_count=1,
    )
    assert first["sha256"] == sha256_file(raw) == second["sha256"]
    with manifest.open(encoding="utf-8", newline="") as handle:
        entries = list(csv.DictReader(handle))
    assert len(entries) == 1
