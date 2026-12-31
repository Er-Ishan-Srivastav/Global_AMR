"""End-to-end tests for DuckDB NCBI medallion pipeline and new Gold serving endpoints."""

from __future__ import annotations

from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from fastapi.testclient import TestClient

from amr_platform.serving.api import _csv_cell, app
from amr_platform.transforms.ncbi_medallion import run_ncbi_medallion


def test_ncbi_medallion_preserves_zero_hit_and_unlinked_ast(tmp_path: Path):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()

    # 3 isolates: 2 with AMR genes + 1 zero-hit eligible isolate
    iso_schema = pa.schema(
        [
            pa.field("target_acc", pa.string()),
            pa.field("biosample_acc", pa.string()),
            pa.field("asm_acc", pa.string()),
            pa.field("scientific_name", pa.string()),
            pa.field("taxgroup_name", pa.string()),
            pa.field("collection_date", pa.string()),
            pa.field("geo_loc_name", pa.string()),
            pa.field("host", pa.string()),
            pa.field("isolation_source", pa.string()),
            pa.field("epi_type", pa.string()),
            pa.field("source_type", pa.string()),
            pa.field("asm_level", pa.string()),
            pa.field("asm_stats_contig_n50", pa.int64()),
            pa.field("asm_stats_length_bp", pa.int64()),
            pa.field("asm_stats_n_contig", pa.int64()),
            pa.field("number_amr_genes", pa.int64()),
            pa.field("number_core_amr_genes", pa.int64()),
            pa.field("number_virulence_genes", pa.int64()),
            pa.field("number_stress_genes", pa.int64()),
            pa.field("number_drugs_tested", pa.int64()),
            pa.field("number_drugs_resistant", pa.int64()),
            pa.field("number_drugs_intermediate", pa.int64()),
            pa.field("number_drugs_sensitive", pa.int64()),
            pa.field("number_drugs_susceptible", pa.int64()),
            pa.field("outbreak", pa.string()),
            pa.field("host_disease", pa.string()),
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
        ]
    )
    iso_rows = [
        {
            "target_acc": "PDT1",
            "biosample_acc": "SAMN1",
            "asm_acc": "GCA_1",
            "scientific_name": "Escherichia coli",
            "taxgroup_name": "E.coli and Shigella",
            "collection_date": "2023-05-01",
            "geo_loc_name": "USA: California",
            "host": "Homo sapiens",
            "isolation_source": "urine",
            "epi_type": "clinical",
            "source_type": "WGS",
            "asm_level": "Contig",
            "asm_stats_contig_n50": 50000,
            "asm_stats_length_bp": 5000000,
            "asm_stats_n_contig": 100,
            "number_amr_genes": 1,
            "number_core_amr_genes": 1,
            "number_virulence_genes": 0,
            "number_stress_genes": 0,
            "number_drugs_tested": 1,
            "number_drugs_resistant": 1,
            "number_drugs_intermediate": 0,
            "number_drugs_sensitive": 0,
            "number_drugs_susceptible": 0,
            "outbreak": None,
            "host_disease": None,
            "AMR_genotypes": [{"element": "blaCTX-M-15", "method": "EXACTP", "plus": False}],
        },
        {
            "target_acc": "PDT2",
            "biosample_acc": "SAMN2",
            "asm_acc": "GCA_2",
            "scientific_name": "Escherichia coli",
            "taxgroup_name": "E.coli and Shigella",
            "collection_date": "2023",
            "geo_loc_name": "India: Delhi",
            "host": "Homo sapiens",
            "isolation_source": "blood",
            "epi_type": "clinical",
            "source_type": "WGS",
            "asm_level": "Contig",
            "asm_stats_contig_n50": 45000,
            "asm_stats_length_bp": 4900000,
            "asm_stats_n_contig": 120,
            "number_amr_genes": 0,
            "number_core_amr_genes": 0,
            "number_virulence_genes": 0,
            "number_stress_genes": 0,
            "number_drugs_tested": 0,
            "number_drugs_resistant": 0,
            "number_drugs_intermediate": 0,
            "number_drugs_sensitive": 0,
            "number_drugs_susceptible": 0,
            "outbreak": None,
            "host_disease": None,
            "AMR_genotypes": [],
        },
        {
            "target_acc": "PDT3",
            "biosample_acc": "SAMN3",
            "asm_acc": "GCA_3",
            "scientific_name": "Klebsiella pneumoniae",
            "taxgroup_name": "Klebsiella pneumoniae",
            "collection_date": "not collected",
            "geo_loc_name": "not collected",
            "host": None,
            "isolation_source": None,
            "epi_type": None,
            "source_type": "WGS",
            "asm_level": "Contig",
            "asm_stats_contig_n50": 40000,
            "asm_stats_length_bp": 5300000,
            "asm_stats_n_contig": 150,
            "number_amr_genes": 1,
            "number_core_amr_genes": 1,
            "number_virulence_genes": 0,
            "number_stress_genes": 0,
            "number_drugs_tested": 0,
            "number_drugs_resistant": 0,
            "number_drugs_intermediate": 0,
            "number_drugs_sensitive": 0,
            "number_drugs_susceptible": 0,
            "outbreak": None,
            "host_disease": None,
            "AMR_genotypes": [{"element": "blaCTX-M-15", "method": "EXACTP", "plus": False}],
        },
    ]
    iso_path = raw_dir / "isolates.parquet"
    pq.write_table(pa.Table.from_pylist(iso_rows, schema=iso_schema), iso_path)

    ast_rows = [
        {
            "target_acc": "PDT1",
            "biosample_acc": "SAMN1",
            "asm_acc": "GCA_1",
            "taxgroup_name": "E.coli and Shigella",
            "scientific_name": "Escherichia coli",
            "collection_date": "2023-05-01",
            "geo_loc_name": "USA: California",
            "antibiotic": "ceftriaxone",
            "phenotype": "resistant",
        },
        {
            "target_acc": "PDT_UNLINKED",
            "biosample_acc": "SAMN9",
            "asm_acc": None,
            "taxgroup_name": "E.coli and Shigella",
            "scientific_name": "Escherichia coli",
            "collection_date": "2023-06-01",
            "geo_loc_name": "India",
            "antibiotic": "ceftriaxone",
            "phenotype": "susceptible",
        },
    ]
    ast_path = raw_dir / "ast.parquet"
    pq.write_table(pa.Table.from_pylist(ast_rows), ast_path)

    result = run_ncbi_medallion(
        isolates_raw=iso_path,
        ast_raw=ast_path,
        bronze_dir=tmp_path / "bronze",
        silver_dir=tmp_path / "silver",
        gold_dir=tmp_path / "gold",
        source_release="2026-12-30-test",
    )
    sc = result["scorecard"]
    assert sc["passed"] is True
    assert sc["metrics"]["isolates_total"] == 3
    assert sc["metrics"]["zero_hit_isolates"] == 1
    assert sc["metrics"]["ast_link_counts"] == {
        "matched_by_asm_acc": 1,
        "unmatched_no_asm_acc": 1,
    }

    # Verify genomic denominator includes zero-hit E. coli isolate (1 hit / 2 eligible = 0.5)
    genes = pq.read_table(tmp_path / "gold" / "genomic_gene_summary.parquet").to_pylist()
    ecoli = [r for r in genes if r["organism_name"] == "E.coli and Shigella"]
    assert len(ecoli) == 1
    assert ecoli[0]["detections"] == 1
    assert ecoli[0]["eligible_isolates"] == 2
    assert abs(ecoli[0]["detection_rate"] - 0.5) < 1e-6

    # Verify cross-species sharing detects blaCTX-M-15 in 2 species
    sharing = pq.read_table(tmp_path / "gold" / "gold_gene_sharing.parquet").to_pylist()
    assert sharing[0]["gene_symbol"] == "blaCTX-M-15"
    assert sharing[0]["species_count"] == 2


def test_csv_formula_injection_neutralized():
    assert _csv_cell("=CMD|' /C calc'!A0").startswith("'")
    assert _csv_cell("+123").startswith("'")
    assert _csv_cell("@SUM(A1)").startswith("'")
    assert _csv_cell("safe-value") == "safe-value"


def test_new_gold_endpoints_and_export_reject_invalid_table():
    client = TestClient(app)
    for route in (
        "/v1/overview",
        "/v1/provenance",
        "/v1/gold/facets",
        "/v1/gold/organisms?limit=5",
        "/v1/gold/ast-annual?limit=5",
        "/v1/gold/ast?limit=5",
        "/v1/gold/genomic?limit=5",
        "/v1/gold/genomic-trends?limit=5",
        "/v1/gold/gene-sharing?limit=5",
        "/v1/gold/geo?source_name=NCBI_ISOLATES&limit=5",
        "/v1/gold/coverage-matrix?limit=5",
        "/v1/gold/reliability?limit=5",
    ):
        resp = client.get(route)
        assert resp.status_code == 200, f"{route} returned {resp.status_code}: {resp.text}"

    bad_export = client.get("/v1/export/not_allowed_table")
    assert bad_export.status_code == 404
