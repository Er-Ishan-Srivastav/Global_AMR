#!/usr/bin/env python3
"""Extract synchronized NCBI AST and isolate snapshots from the public BigQuery dataset.

Authentication uses Application Default Credentials (ADC). The user supplies their
own Google Cloud project for query jobs; no credentials or project identifiers are
stored in this repository. Raw Parquet files are written under data/raw/ncbi/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import date, datetime, timezone
from pathlib import Path

TAXA = (
    "Escherichia coli and Shigella",
    "Klebsiella pneumoniae",
    "Pseudomonas aeruginosa",
    "Acinetobacter baumannii",
    "Staphylococcus aureus",
    "Enterococcus faecium",
    "Enterococcus faecalis",
    "Salmonella enterica",
    "Streptococcus pneumoniae",
    "Campylobacter jejuni",
)
TABLE = "ncbi-pathogen-detect.pdbrowser"

ISOLATES_SQL = f"""
SELECT target_acc, biosample_acc, asm_acc, scientific_name, taxgroup_name,
       collection_date, geo_loc_name, isolation_source, isolation_type, host,
       AMR_genotypes, virulence_genotypes, stress_genotypes, computed_types
FROM `{TABLE}.isolates`
WHERE taxgroup_name IN UNNEST(@taxa)
  AND asm_acc IS NOT NULL
"""

AST_SQL = f"""
SELECT iso.target_acc, iso.biosample_acc, iso.asm_acc, iso.taxgroup_name,
       iso.scientific_name, iso.collection_date, iso.geo_loc_name,
       ast.antibiotic, ast.phenotype, ast.measurement_sign, ast.measurement,
       ast.measurement_units, ast.laboratory_typing_method, ast.testing_standard
FROM `{TABLE}.isolates` AS iso
CROSS JOIN UNNEST(iso.AST_phenotypes) AS ast
WHERE iso.taxgroup_name IN UNNEST(@taxa)
  AND ARRAY_LENGTH(iso.AST_phenotypes) > 0
"""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def extract(dataset: str, project: str, output_dir: Path, snapshot_date: str) -> dict:
    try:
        from google.cloud import bigquery
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise RuntimeError(
            "Install the optional extractor dependencies: "
            "python -m pip install 'google-cloud-bigquery>=3.25,<4' pyarrow"
        ) from exc

    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / f"ncbi_{dataset}_{snapshot_date.replace('-', '')}.parquet"
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite immutable snapshot: {output}")

    client = bigquery.Client(project=project)
    config = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ArrayQueryParameter("taxa", "STRING", list(TAXA))
        ],
        use_query_cache=True,
    )
    sql = ISOLATES_SQL if dataset == "isolates" else AST_SQL
    job = client.query(sql, job_config=config)
    result = job.result()
    arrow = result.to_arrow(create_bqstorage_client=False)
    if arrow.num_rows == 0:
        raise RuntimeError(f"NCBI {dataset} query returned zero rows; refusing empty snapshot")

    pq.write_table(arrow, output, compression="zstd")
    metadata = pq.read_metadata(output)
    if metadata.num_rows != arrow.num_rows:
        output.unlink(missing_ok=True)
        raise RuntimeError("Parquet row-count verification failed; incomplete file removed")

    report = {
        "source_id": f"ncbi_{dataset}_{snapshot_date.replace('-', '')}",
        "dataset": dataset,
        "source_table": f"{TABLE}.isolates",
        "query_job_id": job.job_id,
        "query_location": job.location,
        "snapshot_date": snapshot_date,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "project_id": project,
        "row_count": int(metadata.num_rows),
        "column_count": len(arrow.column_names),
        "columns": arrow.column_names,
        "file": str(output),
        "bytes": output.stat().st_size,
        "sha256": sha256_file(output),
        "taxonomic_groups": list(TAXA),
        "query_parameters": {"taxa": list(TAXA), "assembly_filter": "asm_acc IS NOT NULL" if dataset == "isolates" else None},
        "licence_note": "NCBI Pathogen Detection public data; verify the current upstream terms before redistribution.",
    }
    sidecar = output.with_suffix(".metadata.json")
    sidecar.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=("isolates", "ast", "both"), default="both")
    parser.add_argument("--project", default=os.environ.get("GCP_PROJECT_ID", ""))
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw/ncbi"))
    parser.add_argument("--snapshot-date", default=date.today().isoformat(), help="UTC snapshot label YYYY-MM-DD")
    args = parser.parse_args()
    if not args.project.strip():
        parser.error("Set GCP_PROJECT_ID or pass --project with your Google Cloud project ID.")
    try:
        date.fromisoformat(args.snapshot_date)
    except ValueError:
        parser.error("--snapshot-date must be YYYY-MM-DD")
    datasets = ("isolates", "ast") if args.dataset == "both" else (args.dataset,)
    for dataset in datasets:
        extract(dataset, args.project.strip(), args.output_dir, args.snapshot_date)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
