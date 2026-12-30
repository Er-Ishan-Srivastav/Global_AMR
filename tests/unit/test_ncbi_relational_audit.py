import pytest

from scripts.audit_ncbi_relations import classify_assembly_link


@pytest.mark.parametrize(
    ("accession", "exists", "expected"),
    [
        ("GCF_000001.1", True, "matched_by_asm_acc"),
        ("GCF_000001.1", False, "unmatched_assembly_not_in_isolates"),
        (None, False, "unmatched_no_asm_acc"),
        ("", False, "unmatched_no_asm_acc"),
    ],
)
def test_classify_assembly_link(accession, exists, expected):
    assert classify_assembly_link(accession, exists) == expected

def test_audit_preserves_ast_rows_and_writes_nullable_status(tmp_path):
    import pyarrow as pa
    import pyarrow.parquet as pq

    from scripts.audit_ncbi_relations import audit_snapshots

    isolates_path = tmp_path / "isolates.parquet"
    ast_path = tmp_path / "ast.parquet"
    output_dir = tmp_path / "output"

    pq.write_table(
        pa.table(
            {
                "asm_acc": ["GCF_000001.1"],
                "taxgroup_name": ["Klebsiella pneumoniae"],
            }
        ),
        isolates_path,
    )
    pq.write_table(
        pa.table(
            {
                "target_acc": ["PDT0001.1", "PDT0002.1"],
                "asm_acc": ["GCF_000001.1", None],
                "taxgroup_name": ["Klebsiella pneumoniae", "Klebsiella pneumoniae"],
            }
        ),
        ast_path,
    )

    report = audit_snapshots(
        isolates_path,
        ast_path,
        output_dir,
        "2026-12-31",
        batch_size=1,
    )

    classified_path = output_dir / "ncbi_ast_20261231_assembly_linked.parquet"
    classified = pq.read_table(classified_path)

    assert report["all_ast_rows_preserved"] is True
    assert report["ast_classified_rows"] == 2
    assert report["assembly_link_status_counts"] == {
        "matched_by_asm_acc": 1,
        "unmatched_no_asm_acc": 1,
    }
    assert classified.column("assembly_link_status").to_pylist() == [
        "matched_by_asm_acc",
        "unmatched_no_asm_acc",
    ]
    assert classified.schema.field("assembly_link_status").nullable is True

