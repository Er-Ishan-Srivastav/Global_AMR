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
