from pathlib import Path

import pytest

from amr_platform.ingestion.glass import normalize_glass_clinical
from amr_platform.ingestion.ncbi import normalize_ncbi_findings, normalize_ncbi_isolates


def test_glass_adapter_preserves_unavailable_counts_as_null(tmp_path: Path):
    source = tmp_path / "glass.csv"
    source.write_text(
        "Country,Year,Organism,Antimicrobial,Tested,Resistant\n"
        "India,2024,Escherichia coli,Ceftriaxone,,\n",
        encoding="utf-8",
    )
    output = tmp_path / "canonical.csv"
    result = normalize_glass_clinical(source, output, source_release="GLASS-2024")
    assert result["rows"] == 1
    content = output.read_text(encoding="utf-8")
    assert "WHO_GLASS" in content
    assert ",,," in content


def test_glass_adapter_rejects_resistant_above_tested(tmp_path: Path):
    source = tmp_path / "glass.csv"
    source.write_text(
        "country_name,year,pathogen,antimicrobial,resistant_count,tested_count\n"
        "India,2024,E. coli,Ceftriaxone,12,10\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="exceeds"):
        normalize_glass_clinical(source, tmp_path / "out.csv")


def test_ncbi_isolate_adapter_maps_common_headers(tmp_path: Path):
    source = tmp_path / "isolates.csv"
    source.write_text(
        "biosample,organism,assembly_accession,collection_date\n"
        "SAMN0001,Escherichia coli,GCA_000001.1,2024-02-01\n",
        encoding="utf-8",
    )
    output = tmp_path / "canonical.csv"
    result = normalize_ncbi_isolates(source, output, source_release="NCBI-2024-01")
    assert result["rows"] == 1
    text = output.read_text(encoding="utf-8")
    assert "SAMN0001" in text
    assert "NCBI_Pathogen_Detection" in text


def test_ncbi_findings_reject_unknown_finding_type(tmp_path: Path):
    source = tmp_path / "findings.csv"
    source.write_text("isolate_id,finding_type\nS1,unknown\n", encoding="utf-8")
    with pytest.raises(ValueError, match="finding_type"):
        normalize_ncbi_findings(source, tmp_path / "out.csv")
