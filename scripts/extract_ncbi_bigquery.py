#!/usr/bin/env python3
"""Extract complete, synchronized NCBI isolate and AST snapshots from BigQuery.

All taxonomic groups in pdbrowser.isolates are included. The isolate export is
assembly-backed; the AST export retains every available AST observation,
including observations without an assembly accession. Raw Parquet files and
metadata sidecars are written under data/raw/ncbi/.

Actual extraction requires an explicit maximum-bytes-billed ceiling. Use
--dry-run first to estimate the scan without downloading records.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

TABLE = "ncbi-pathogen-detect.pdbrowser"

ISOLATES_SQL = f"""
SELECT
    target_acc, biosample_acc, asm_acc, scientific_name, taxgroup_name,
    creation_date, collection_date, geo_loc_name, lat_lon, isolation_source,
    host, epi_type, serovar, serotype, AMR_genotypes, number_amr_genes,
    AMR_genotypes_core, number_core_amr_genes, virulence_genotypes,
    number_virulence_genes, stress_genotypes, number_stress_genes,
    computed_types, number_drugs_tested, number_drugs_resistant,
    number_drugs_intermediate, number_drugs_sensitive,
    number_drugs_susceptible, source_type, asm_level, assembly_method,
    asm_stats_contig_n50, asm_stats_length_bp, asm_stats_n_contig,
    LibraryLayout, Platform, Run, sra_center, sra_release_date,
    bioproject_acc, species_taxid, taxid, outbreak, host_disease, checksum
FROM `{TABLE}.isolates`
WHERE asm_acc IS NOT NULL
"""

AST_SQL = f"""
SELECT
    iso.target_acc, iso.biosample_acc, iso.asm_acc, iso.taxgroup_name,
    iso.scientific_name, iso.collection_date, iso.geo_loc_name,
    ast.antibiotic, ast.phenotype
FROM `{TABLE}.isolates` AS iso
CROSS JOIN UNNEST(iso.AST_phenotypes) AS ast
WHERE ARRAY_LENGTH(iso.AST_phenotypes) > 0
"""

QUERIES = {"isolates": ISOLATES_SQL, "ast": AST_SQL}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _taxonomic_group_counts(table: Any) -> dict[str, int]:
    """Return counts by source taxgroup_name without filtering the source."""
    names = table.column("taxgroup_name").to_pylist()
    counts: dict[str, int] = {}
    for name in names:
        key = name if name is not None else "__NULL__"
        counts[key] = counts.get(key, 0) + 1
    return dict(sorted(counts.items()))


def _load_dependencies() -> tuple[Any, Any]:
    try:
        from google.cloud import bigquery
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise RuntimeError(
            "Install the optional extractor dependencies in the project venv."
        ) from exc
    return bigquery, pq


def _query_config(bigquery: Any, maximum_bytes_billed: int | None, dry_run: bool) -> Any:
    return bigquery.QueryJobConfig(
        dry_run=dry_run,
        use_query_cache=not dry_run,
        maximum_bytes_billed=maximum_bytes_billed,
    )


def extract(
    dataset: str,
    project: str,
    output_dir: Path,
    snapshot_date: str,
    maximum_bytes_billed: int | None,
    dry_run: bool = False,
) -> dict:
    bigquery, pq = _load_dependencies()
    client = bigquery.Client(project=project)
    job = client.query(
        QUERIES[dataset],
        job_config=_query_config(bigquery, maximum_bytes_billed, dry_run),
    )

    if dry_run:
        report = {
            "dataset": dataset,
            "dry_run": True,
            "estimated_bytes_processed": int(job.total_bytes_processed or 0),
            "estimated_gib": round((job.total_bytes_processed or 0) / 1024**3, 3),
            "source_table": f"{TABLE}.isolates",
            "taxonomic_filter": None,
            "assembly_filter": "asm_acc IS NOT NULL" if dataset == "isolates" else None,
        }
        print(json.dumps(report, indent=2))
        return report

    result = job.result()
    arrow = result.to_arrow(create_bqstorage_client=False)
    if arrow.num_rows == 0:
        raise RuntimeError(f"NCBI {dataset} query returned zero rows; refusing empty snapshot")

    output_dir.mkdir(parents=True, exist_ok=True)
    stem = f"ncbi_{dataset}_{snapshot_date.replace('-', '')}"
    output = output_dir / f"{stem}.parquet"
    sidecar = output.with_suffix(".metadata.json")
    if output.exists() or sidecar.exists():
        raise FileExistsError(f"Refusing to overwrite immutable snapshot: {output}")

    with tempfile.NamedTemporaryFile(
        prefix=f".{stem}_", suffix=".parquet.tmp", dir=output_dir, delete=False
    ) as temporary:
        temporary_path = Path(temporary.name)

    try:
        pq.write_table(arrow, temporary_path, compression="zstd")
        metadata = pq.read_metadata(temporary_path)
        if metadata.num_rows != arrow.num_rows:
            raise RuntimeError("Parquet row-count verification failed")

        report = {
            "source_id": f"{stem}",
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
            "bytes": temporary_path.stat().st_size,
            "sha256": sha256_file(temporary_path),
            "taxonomic_filter": None,
            "taxonomic_group_counts": _taxonomic_group_counts(arrow),
            "assembly_filter": "asm_acc IS NOT NULL" if dataset == "isolates" else None,
            "ast_grain": "one row per unnested AST_phenotypes observation" if dataset == "ast" else None,
            "licence_note": (
                "NCBI Pathogen Detection public data; verify current upstream terms "
                "before redistribution."
            ),
        }
        return {"report": report, "temporary_path": temporary_path, "output": output, "sidecar": sidecar}
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", choices=("isolates", "ast", "both"), default="both")
    parser.add_argument("--project", default=os.environ.get("GCP_PROJECT_ID", ""))
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw/ncbi"))
    parser.add_argument(
        "--snapshot-date",
        default=datetime.now(timezone.utc).date().isoformat(),
        help="UTC snapshot label YYYY-MM-DD",
    )
    parser.add_argument(
        "--maximum-bytes-billed",
        type=int,
        help="Required for actual extraction; BigQuery maximum bytes billed per query.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Estimate bytes processed without executing queries or downloading data.",
    )
    args = parser.parse_args()

    if not args.project.strip():
        parser.error("Set GCP_PROJECT_ID or pass --project with your Google Cloud project ID.")
    try:
        date.fromisoformat(args.snapshot_date)
    except ValueError:
        parser.error("--snapshot-date must be YYYY-MM-DD")
    if not args.dry_run and args.maximum_bytes_billed is None:
        parser.error("--maximum-bytes-billed is required unless --dry-run is specified")
    if args.maximum_bytes_billed is not None and args.maximum_bytes_billed <= 0:
        parser.error("--maximum-bytes-billed must be a positive integer")

    datasets = ("isolates", "ast") if args.dataset == "both" else (args.dataset,)
    if args.dry_run:
        for dataset in datasets:
            extract(
                dataset, args.project.strip(), args.output_dir, args.snapshot_date,
                args.maximum_bytes_billed, dry_run=True,
            )
        return 0

    # Preflight both queries and all destination names before either result is
    # downloaded. Keep outputs temporary until both datasets have completed.
    bigquery, _ = _load_dependencies()
    client = bigquery.Client(project=args.project.strip())
    for dataset in datasets:
        output = args.output_dir / f"ncbi_{dataset}_{args.snapshot_date.replace('-', '')}.parquet"
        if output.exists() or output.with_suffix(".metadata.json").exists():
            raise FileExistsError(f"Refusing to overwrite immutable snapshot: {output}")
        job = client.query(
            QUERIES[dataset],
            job_config=_query_config(bigquery, args.maximum_bytes_billed, dry_run=True),
        )
        print(json.dumps({
            "dataset": dataset,
            "estimated_bytes_processed": int(job.total_bytes_processed or 0),
            "maximum_bytes_billed": args.maximum_bytes_billed,
        }))

    staged: list[dict] = []
    try:
        for dataset in datasets:
            staged.append(
                extract(
                    dataset, args.project.strip(), args.output_dir, args.snapshot_date,
                    args.maximum_bytes_billed,
                )
            )
        # Publish the pair only after both queries and Parquet validations succeed.
        for item in staged:
            item["temporary_path"].replace(item["output"])
        for item in staged:
            item["sidecar"].write_text(
                json.dumps(item["report"], indent=2), encoding="utf-8"
            )
            print(json.dumps(item["report"], indent=2))
    except Exception:
        for item in staged:
            item["temporary_path"].unlink(missing_ok=True)
            item["output"].unlink(missing_ok=True)
            item["sidecar"].unlink(missing_ok=True)
        raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
