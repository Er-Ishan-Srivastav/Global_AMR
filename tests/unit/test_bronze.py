import pyarrow.parquet as pq
import pytest

from amr_platform.transforms.bronze import build_bronze


def test_build_bronze_preserves_source_values_and_adds_provenance(tmp_path):
    source = tmp_path / "isolates.csv"
    source.write_text(
        "isolate_id,collection_date,asm_acc\n"
        "SYN_001,2024-01-15,\n"
        "SYN_002,2024-03-02,\n",
        encoding="utf-8",
    )
    output = tmp_path / "bronze" / "isolates.parquet"

    result = build_bronze(
        source,
        output,
        data_source="SYNTHETIC_FIXTURE",
        source_release="synthetic-fixture-1",
    )

    table = pq.read_table(output)
    rows = table.to_pylist()

    assert result["row_count"] == 2
    assert rows[0]["collection_date"] == "2024-01-15"
    assert rows[0]["asm_acc"] == ""
    assert rows[1]["collection_date"] == "2024-03-02"
    assert rows[0]["_bronze_source_file"] == "isolates.csv"
    assert rows[0]["_bronze_source_sha256"] == result["source_sha256"]
    assert table.schema.metadata[b"data_source"] == b"SYNTHETIC_FIXTURE"
    assert table.schema.metadata[b"source_release"] == b"synthetic-fixture-1"


def test_build_bronze_refuses_to_overwrite_existing_output(tmp_path):
    source = tmp_path / "source.csv"
    source.write_text("id\n1\n", encoding="utf-8")
    output = tmp_path / "output.parquet"

    build_bronze(
        source,
        output,
        data_source="SYNTHETIC_FIXTURE",
        source_release="release-1",
    )

    with pytest.raises(FileExistsError):
        build_bronze(
            source,
            output,
            data_source="SYNTHETIC_FIXTURE",
            source_release="release-1",
        )


def test_build_bronze_rejects_malformed_csv(tmp_path):
    source = tmp_path / "malformed.csv"
    source.write_text("id,name\n1\n", encoding="utf-8")

    with pytest.raises(ValueError, match="fewer values"):
        build_bronze(
            source,
            tmp_path / "output.parquet",
            data_source="SYNTHETIC_FIXTURE",
            source_release="release-1",
        )


def test_build_bronze_rejects_duplicate_headers(tmp_path):
    source = tmp_path / "duplicate.csv"
    source.write_text("id,id\n1,2\n", encoding="utf-8")

    with pytest.raises(ValueError, match="duplicate"):
        build_bronze(
            source,
            tmp_path / "output.parquet",
            data_source="SYNTHETIC_FIXTURE",
            source_release="release-1",
        )