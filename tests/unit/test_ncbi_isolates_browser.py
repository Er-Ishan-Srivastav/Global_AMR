from __future__ import annotations

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from amr_platform.ingestion.ncbi_isolates_browser import (
    build_ncbi_isolates_browser_silver,
)


def _source(path):
    schema = pa.schema(
        [
            pa.field("taxgroup_name", pa.string()),
            pa.field("scientific_name", pa.string()),
            pa.field("asm_acc", pa.string()),
            pa.field("biosample_acc", pa.string()),
            pa.field("number_amr_genes", pa.int64()),
            pa.field("number_core_amr_genes", pa.int64()),
            pa.field("number_virulence_genes", pa.int64()),
            pa.field("number_stress_genes", pa.int64()),
            pa.field(
                "AMR_genotypes",
                pa.list_(
                    pa.struct(
                        [
                            pa.field("element", pa.string()),
                            pa.field("method", pa.string()),
                            pa.field("plus", pa.bool_()),
                        ]
                    )
                ),
            ),
            pa.field("AMR_genotypes_core", pa.list_(pa.string())),
            pa.field(
                "virulence_genotypes",
                pa.list_(
                    pa.struct(
                        [
                            pa.field("element", pa.string()),
                            pa.field("method", pa.string()),
                        ]
                    )
                ),
            ),
            pa.field(
                "stress_genotypes",
                pa.list_(
                    pa.struct(
                        [
                            pa.field("element", pa.string()),
                            pa.field("method", pa.string()),
                        ]
                    )
                ),
            ),
            pa.field(
                "AST_phenotypes",
                pa.list_(
                    pa.struct(
                        [
                            pa.field("phenotype", pa.string()),
                            pa.field("antibiotic", pa.string()),
                        ]
                    )
                ),
            ),
            pa.field("isolate_identifiers", pa.list_(pa.string())),
            pa.field(
                "computed_types",
                pa.struct(
                    [
                        pa.field("antigen_formula", pa.string()),
                        pa.field("serotype", pa.string()),
                    ]
                ),
            ),
        ]
    )
    rows = [
        {
            "taxgroup_name": "Acinetobacter baumannii",
            "scientific_name": "Acinetobacter baumannii",
            "asm_acc": "GCA_000000001.1",
            "biosample_acc": "SAMN00000001",
            "number_amr_genes": 2,
            "number_core_amr_genes": 1,
            "number_virulence_genes": 1,
            "number_stress_genes": 0,
            "AMR_genotypes": [
                {"element": "blaOXA-23", "method": "COMPLETE", "plus": False},
                {"element": "blaOXA-23", "method": "PARTIAL_END_OF_CONTIG", "plus": False},
            ],
            "AMR_genotypes_core": ["blaOXA-23=COMPLETE"],
            "virulence_genotypes": [{"element": "s025", "method": "COMPLETE"}],
            "stress_genotypes": [],
            "AST_phenotypes": [{"phenotype": "resistant", "antibiotic": "amikacin"}],
            "isolate_identifiers": ["ISO-1", "RUN-1"],
            "computed_types": {"antigen_formula": "4:e,h:e,n,x", "serotype": "Chester"},
        },
        {
            "taxgroup_name": "Streptococcus pyogenes",
            "scientific_name": "Streptococcus pyogenes",
            "asm_acc": "GCA_000000002.1",
            "biosample_acc": "SAMN00000002",
            "number_amr_genes": 0,
            "number_core_amr_genes": 0,
            "number_virulence_genes": 0,
            "number_stress_genes": 0,
            "AMR_genotypes": [],
            "AMR_genotypes_core": [],
            "virulence_genotypes": [],
            "stress_genotypes": [],
            "AST_phenotypes": [],
            "isolate_identifiers": ["ISO-2"],
            "computed_types": None,
        },
    ]
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), path)


def test_builds_eight_tables_and_preserves_zero_hits_and_duplicate_methods(tmp_path):
    source = tmp_path / "bronze.parquet"
    _source(source)
    output = tmp_path / "silver"

    result = build_ncbi_isolates_browser_silver(
        source,
        output,
        source_release="ncbi-snapshot-test",
        expected_isolates=2,
    )

    assert set(result["tables"]) == {
        "ncbi_isolates",
        "ncbi_amr_findings",
        "ncbi_core_amr_findings",
        "ncbi_virulence_findings",
        "ncbi_stress_findings",
        "ncbi_ast_phenotypes",
        "ncbi_isolate_identifiers",
        "ncbi_computed_types",
    }
    isolates = pq.read_table(output / "ncbi_isolates.parquet")
    findings = pq.read_table(output / "ncbi_amr_findings.parquet").to_pylist()
    assert isolates.num_rows == 2
    assert len(findings) == 2
    assert {row["method"] for row in findings} == {"COMPLETE", "PARTIAL_END_OF_CONTIG"}
    assert pq.read_table(output / "ncbi_ast_phenotypes.parquet").num_rows == 1
    assert pq.read_table(output / "ncbi_isolate_identifiers.parquet").num_rows == 3
    assert pq.read_table(output / "ncbi_computed_types.parquet").num_rows == 1
    assert (
        pq.read_table(output / "ncbi_amr_findings.parquet").schema.metadata[b"source_release"]
        == b"ncbi-snapshot-test"
    )


def test_rejects_count_mismatch(tmp_path):
    source = tmp_path / "bronze.parquet"
    _source(source)
    table = pq.read_table(source).to_pylist()
    table[0]["number_amr_genes"] = 99
    pq.write_table(pa.Table.from_pylist(table, schema=pq.read_schema(source)), source)

    with pytest.raises(ValueError, match="number_amr_genes"):
        build_ncbi_isolates_browser_silver(
            source,
            tmp_path / "silver",
            source_release="ncbi-snapshot-test",
            expected_isolates=2,
        )


def test_refuses_to_overwrite_existing_silver_directory(tmp_path):
    source = tmp_path / "bronze.parquet"
    _source(source)
    output = tmp_path / "silver"
    output.mkdir()
    with pytest.raises(FileExistsError, match="refusing overwrite"):
        build_ncbi_isolates_browser_silver(
            source,
            output,
            source_release="ncbi-snapshot-test",
            expected_isolates=2,
        )
