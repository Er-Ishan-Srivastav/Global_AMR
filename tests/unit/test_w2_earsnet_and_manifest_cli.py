from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from amr_platform.ingestion.earsnet import normalize_earsnet_clinical


def test_earsnet_long_format_pairs_pct_and_tested_without_guessing_numerator(tmp_path: Path):
    raw = tmp_path / "earsnet_atlas.csv"
    raw.write_text(
        "HealthTopic,Population,Indicator,Unit,Time,RegionCode,RegionName,NumValue\n"
        "Antimicrobial resistance,Escherichia coli|Carbapenems,"
        '"R - resistant isolates, percentage",%,2023,FR,France,0.4\n'
        "Antimicrobial resistance,Escherichia coli|Carbapenems,"
        '"Total tested isolates",N,2023,FR,France,12450\n',
        encoding="utf-8",
    )
    out = tmp_path / "earsnet_norm.csv"
    result = normalize_earsnet_clinical(raw, out, source_release="EARS-NET-2024")
    assert result["format"] == "ecdc_atlas_long"
    assert result["rows"] == 1
    with out.open(encoding="utf-8", newline="") as handle:
        row = next(csv.DictReader(handle))
    assert row["country_code"] == "FRA"
    assert row["country_code_raw"] == "FR"
    assert row["pathogen"] == "Escherichia coli"
    assert row["antimicrobial"] == "Carbapenems"
    assert row["tested_count"] == "12450"
    assert row["reported_resistance_pct"] == "0.4"
    assert row["resistant_count"] == ""
    assert row["measure_type"] == "percent_resistant"


def test_earsnet_flat_format_detects_percentage_mismatch(tmp_path: Path):
    raw = tmp_path / "earsnet_flat.csv"
    raw.write_text(
        "country_name,country_code,year,pathogen,antimicrobial,"
        "resistant_count,tested_count,reported_resistance_pct\n"
        "Belgium,BE,2012,Escherichia coli,Penicillins,50,100,80.0\n",
        encoding="utf-8",
    )
    out = tmp_path / "earsnet_flat_norm.csv"
    res = normalize_earsnet_clinical(raw, out, source_release="EARS-NET-2024")
    assert res["format"] == "flat"
    assert len(res["integrity_warnings"]) == 1

    strict_out = tmp_path / "earsnet_strict.csv"
    with pytest.raises(ValueError, match="recomputed"):
        normalize_earsnet_clinical(raw, strict_out, strict_integrity=True)


def test_register_raw_source_cli_handles_parquet_and_blocks_synthetic(tmp_path: Path):
    repo_root = Path(__file__).resolve().parents[2]
    script = repo_root / "scripts" / "register_raw_source.py"
    pq_file = tmp_path / "isolates.parquet"
    pq.write_table(pa.table({"target_acc": ["PDT1", "PDT2", "PDT3"]}), pq_file)
    manifest = tmp_path / "source_manifest.csv"

    proc = subprocess.run(
        [
            sys.executable,
            str(script),
            "--raw-file",
            str(pq_file),
            "--source-id",
            "ncbi_isolates_50k",
            "--source-url",
            "https://www.ncbi.nlm.nih.gov/pathogens/",
            "--release-version",
            "2026-12-24",
            "--licence",
            "US Federal Public Domain",
            "--manifest",
            str(manifest),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    with manifest.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 1
    assert rows[0]["row_count"] == "3"
    assert len(rows[0]["sha256"]) == 64

    synth = tmp_path / "synthetic.csv"
    synth.write_text("data_source,val\nSYNTHETIC_FIXTURE,1\n", encoding="utf-8")
    bad = subprocess.run(
        [
            sys.executable,
            str(script),
            "--raw-file",
            str(synth),
            "--source-id",
            "bad_synth",
            "--source-url",
            "local",
            "--release-version",
            "0",
            "--licence",
            "none",
            "--manifest",
            str(manifest),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad.returncode != 0
