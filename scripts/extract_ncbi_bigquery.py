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
    """Build a BigQuery config without serializing an unset optional limit."""
    kwargs: dict[str, Any] = {
        "dry_run": dry_run,
        "use_query_cache": not dry_run,
    }
    if maximum_bytes_billed is not None:
        if maximum_bytes_billed <= 0:
            raise ValueError("maximum_bytes_billed must be positive")
        kwargs["maximum_bytes_billed"] = maximum_bytes_billed
    return bigquery.QueryJobConfig(**kwargs)


def _atomic_write_json(path: Path, payload: dict) -> None:
    """Write a metadata sidecar atomically so interrupted writes are not mistaken for complete."""
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    temporary.replace(path)


def extract(
    dataset: str,
    project: str,
    output_dir: Path,
    snapshot_date: str,
    maximum_bytes_billed: int | None,
    dry_run: bool = False,
) -> dict:
    """Extract and publish one dataset independently.

    A completed isolate snapshot is retained even if the subsequent AST
    extraction fails. This avoids losing a long successful download because
    the second dataset encounters a transient API, quota, or network error.
    """
    bigquery, pq = _load_dependencies()
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = f"ncbi_{dataset}_{snapshot_date.replace('-', '')}"
    output = output_dir / f"{stem}.parquet"
    sidecar = output.with_suffix(".metadata.json")

    if not dry_run and (output.exists() or sidecar.exists()):
        raise FileExistsError(f"Refusing to overwrite immutable snapshot: {output}")

    client = bigquery.Client(project=project)
    print(f"[{dataset}] Submitting BigQuery query (dry_run={dry_run})...", flush=True)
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
        print(json.dumps(report, indent=2), flush=True)
        return report

    print(f"[{dataset}] Query accepted; waiting for results (job_id={job.job_id})...", flush=True)
    result = job.result()
    print(
        f"[{dataset}] Query complete; streaming result batches through BigQuery REST...",
        flush=True,
    )

    temporary_path: Path | None = None
    writer: Any = None
    row_count = 0
    columns: list[str] = []
    group_counts: dict[str, int] = {}
    try:
        with tempfile.NamedTemporaryFile(
            prefix=f".{stem}_", suffix=".parquet.tmp", dir=output_dir, delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)

        # Never materialize the full result in RAM: NCBI isolate rows contain
        # nested/repeated genotype records and can exceed workstation memory.
        for batch_number, batch in enumerate(
            result.to_arrow_iterable(create_bqstorage_client=False), start=1
        ):
            if writer is None:
                columns = list(batch.schema.names)
                writer = pq.ParquetWriter(temporary_path, batch.schema, compression="zstd")

            writer.write_batch(batch)
            row_count += batch.num_rows

            if "taxgroup_name" in batch.schema.names:
                for name in batch.column("taxgroup_name").to_pylist():
                    key = name if name is not None else "__NULL__"
                    group_counts[key] = group_counts.get(key, 0) + 1

            print(
                f"[{dataset}] Batch {batch_number}: {batch.num_rows:,} rows "
                f"(total {row_count:,})",
                flush=True,
            )

        if writer is not None:
            writer.close()
            writer = None

        if row_count == 0:
            raise RuntimeError(
                f"NCBI {dataset} query returned zero rows; refusing empty snapshot"
            )

        metadata = pq.read_metadata(temporary_path)
        if metadata.num_rows != row_count:
            raise RuntimeError(
                f"Parquet row-count verification failed: expected {row_count}, "
                f"found {metadata.num_rows}"
            )

        report = {
            "source_id": stem,
            "dataset": dataset,
            "source_table": f"{TABLE}.isolates",
            "query_job_id": job.job_id,
            "query_location": job.location,
            "snapshot_date": snapshot_date,
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
            "project_id": project,
            "row_count": int(metadata.num_rows),
            "column_count": len(columns),
            "columns": columns,
            "file": str(output),
            "bytes": temporary_path.stat().st_size,
            "sha256": sha256_file(temporary_path),
            "taxonomic_filter": None,
            "taxonomic_group_counts": dict(sorted(group_counts.items())),
            "assembly_filter": "asm_acc IS NOT NULL" if dataset == "isolates" else None,
            "ast_grain": (
                "one row per unnested AST_phenotypes observation" if dataset == "ast" else None
            ),
            "licence_note": (
                "NCBI Pathogen Detection public data; verify current upstream terms "
                "before redistribution."
            ),
        }

        # Publish the data file first, then its sidecar as the completion marker.
        temporary_path.replace(output)
        temporary_path = None
        _atomic_write_json(sidecar, report)
        print(
            f"[{dataset}] COMPLETE: {report['row_count']:,} rows, "
            f"{report['bytes']:,} bytes, sha256={report['sha256']}",
            flush=True,
        )
        print(json.dumps(report, indent=2), flush=True)
        return report
    except Exception:
        if writer is not None:
            writer.close()
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        # If metadata publication failed, remove the data file so an incomplete
        # snapshot is not mistaken for a completed immutable acquisition.
        if output.exists() and not sidecar.exists():
            output.unlink(missing_ok=True)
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
    # Process sequentially and publish each successful dataset immediately.
    # A failure in AST must not delete a completed isolate snapshot.
    for dataset in datasets:
        extract(
            dataset,
            args.project.strip(),
            args.output_dir,
            args.snapshot_date,
            args.maximum_bytes_billed,
            dry_run=args.dry_run,
        )
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
