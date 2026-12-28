from pathlib import Path

from amr_platform.ingestion.provenance import detect_synthetic_csv_inputs


def test_detects_synthetic_source_release(tmp_path: Path):
    source = tmp_path / "source.csv"
    source.write_text(
        "isolate_id,source_release\nSYN_001,synthetic-fixture-1\n",
        encoding="utf-8",
    )
    assert detect_synthetic_csv_inputs([source]) == [str(source)]


def test_does_not_flag_real_source_release(tmp_path: Path):
    source = tmp_path / "source.csv"
    source.write_text(
        "isolate_id,source_release,data_source\nS1,NCBI_PD_2026_01,NCBI\n",
        encoding="utf-8",
    )
    assert detect_synthetic_csv_inputs([source]) == []


def test_ignores_synthetic_word_in_non_provenance_columns(tmp_path: Path):
    source = tmp_path / "source.csv"
    source.write_text(
        "isolate_id,organism_name\nS1,Synthetic organism name\n",
        encoding="utf-8",
    )
    assert detect_synthetic_csv_inputs([source]) == []
