#!/usr/bin/env python3
"""Extract complete, synchronized NCBI isolate and AST snapshots from BigQuery.

All taxonomic groups in pdbrowser.isolates are included. Isolates are
assembly-backed; AST retains every available AST_phenotypes observation.
Results are written incrementally to Parquet using paginated BigQuery REST
results, without requiring the BigQuery Storage API.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from datetime import date, datetime, timezone
from decimal import Decimal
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


def _load_dependencies() -> tuple[Any, Any, Any]:
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
        from google.cloud import bigquery
    except ImportError as exc:
        raise RuntimeError(
            "Install the optional extractor dependencies in the project venv."
        ) from exc
    return bigquery, pa, pq


def _query_config(bigquery: Any, maximum_bytes_billed: int | None, dry_run: bool) -> Any:
    kwargs: dict[str, Any] = {"dry_run": dry_run, "use_query_cache": not dry_run}
    if maximum_bytes_billed is not None:
        if maximum_bytes_billed <= 0:
            raise ValueError("maximum_bytes_billed must be positive")
        kwargs["maximum_bytes_billed"] = maximum_bytes_billed
    return bigquery.QueryJobConfig(**kwargs)


def _normalise_value(value: Any) -> Any:
    """Convert BigQuery Row/nested Row values into Arrow-compatible Python values."""
    if value is None:
        return None
    if hasattr(value, "items"):
        return {str(k): _normalise_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalise_value(v) for v in value]
    if isinstance(value, Decimal):
        return value
    return value


def _arrow_type(field: Any, pa: Any) -> Any:
    kind = field.field_type.upper()
    if kind in {"STRING", "GEOGRAPHY", "JSON"}:
        value_type = pa.string()
    elif kind in {"BYTES"}:
        value_type = pa.binary()
    elif kind in {"INTEGER", "INT64"}:
        value_type = pa.int64()
    elif kind in {"FLOAT", "FLOAT64"}:
        value_type = pa.float64()
    elif kind in {"BOOLEAN", "BOOL"}:
        value_type = pa.bool_()
    elif kind == "TIMESTAMP":
        value_type = pa.timestamp("us", tz="UTC")
    elif kind == "DATETIME":
        value_type = pa.timestamp("us")
    elif kind == "DATE":
        value_type = pa.date32()
    elif kind == "TIME":
        value_type = pa.time64("us")
    elif kind == "NUMERIC":
        value_type = pa.decimal128(38, 9)
    elif kind == "BIGNUMERIC":
        value_type = pa.decimal256(76, 38)
    elif kind in {"RECORD", "STRUCT"}:
        value_type = pa.struct(
            [
                pa.field(child.name, _arrow_type(child, pa), nullable=child.mode != "REQUIRED")
                for child in field.fields
            ]
        )
    else:
        raise ValueError(f"Unsupported BigQuery field type {field.field_type!r} for {field.name}")
    if field.mode == "REPEATED":
        return pa.list_(value_type)
    return value_type


def _arrow_schema(schema: list[Any], pa: Any) -> Any:
    return pa.schema(
        [
            pa.field(field.name, _arrow_type(field, pa), nullable=field.mode != "REQUIRED")
            for field in schema
        ]
    )


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    temporary.replace(path)


def _resolve_job(
    client: Any,
    bigquery: Any,
    dataset: str,
    project: str,
    maximum_bytes_billed: int | None,
    dry_run: bool,
    resume_job_id: str | None,
) -> Any:
    if resume_job_id:
        job = client.get_job(resume_job_id, project=project)
        if job.project != project:
            raise ValueError("Resume job belongs to a different Google Cloud project.")
        expected = " ".join(QUERIES[dataset].split())
        actual = " ".join((job.query or "").split())
        if actual != expected:
            raise ValueError(
                f"Job {resume_job_id} SQL does not match the current {dataset} extractor query."
            )
        if job.state != "DONE":
            raise RuntimeError(f"Job {resume_job_id} is not complete (state={job.state}).")
        if job.error_result:
            raise RuntimeError(f"BigQuery job failed: {job.error_result}")
        print(
            f"[{dataset}] Recovering completed job {resume_job_id} (cache_hit={job.cache_hit})...",
            flush=True,
        )
        return job
    print(f"[{dataset}] Submitting BigQuery query (dry_run={dry_run})...", flush=True)
    return client.query(
        QUERIES[dataset],
        job_config=_query_config(bigquery, maximum_bytes_billed, dry_run),
    )


def extract(
    dataset: str,
    project: str,
    output_dir: Path,
    snapshot_date: str,
    maximum_bytes_billed: int | None,
    dry_run: bool = False,
    resume_job_id: str | None = None,
    page_size: int = 5000,
) -> dict[str, Any]:
    bigquery, pa, pq = _load_dependencies()
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = f"ncbi_{dataset}_{snapshot_date.replace('-', '')}"
    output = output_dir / f"{stem}.parquet"
    sidecar = output.with_suffix(".metadata.json")
    if not dry_run and (output.exists() or sidecar.exists()):
        raise FileExistsError(f"Refusing to overwrite immutable snapshot: {output}")
    if page_size < 1:
        raise ValueError("page_size must be positive")

    client = bigquery.Client(project=project)
    job = _resolve_job(
        client, bigquery, dataset, project, maximum_bytes_billed, dry_run, resume_job_id
    )
    if dry_run:
        report = {
            "dataset": dataset,
            "dry_run": True,
            "estimated_bytes_processed": int(job.total_bytes_processed or 0),
            "estimated_gib": round((job.total_bytes_processed or 0) / 1024**3, 3),
            "source_table": f"{TABLE}.isolates",
            "taxonomic_filter": None,
        }
        print(json.dumps(report, indent=2), flush=True)
        return report

    result = job.result(page_size=page_size)
    expected_rows = int(result.total_rows or 0)
    if expected_rows <= 0:
        raise RuntimeError(f"BigQuery job {job.job_id} returned no rows; refusing empty snapshot.")
    print(
        f"[{dataset}] Job {job.job_id} returned {expected_rows:,} rows; "
        f"retrieving REST pages of up to {page_size:,}...",
        flush=True,
    )

    temporary_path: Path | None = None
    writer: Any = None
    row_count = 0
    columns = [field.name for field in result.schema]
    group_counts: dict[str, int] = {}
    try:
        with tempfile.NamedTemporaryFile(
            prefix=f".{stem}_", suffix=".parquet.tmp", dir=output_dir, delete=False
        ) as temporary:
            temporary_path = Path(temporary.name)

        schema = _arrow_schema(result.schema, pa)
        writer = pq.ParquetWriter(temporary_path, schema, compression="zstd")
        for page_number, page in enumerate(result.pages, start=1):
            records = [_normalise_value(dict(row.items())) for row in page]
            if not records:
                continue
            table = pa.Table.from_pylist(records, schema=schema)
            writer.write_table(table, row_group_size=page_size)
            row_count += table.num_rows
            if "taxgroup_name" in table.column_names:
                for name in table.column("taxgroup_name").to_pylist():
                    key = name if name is not None else "__NULL__"
                    group_counts[key] = group_counts.get(key, 0) + 1
            print(
                f"[{dataset}] REST page {page_number}: {table.num_rows:,} rows "
                f"(total {row_count:,}/{expected_rows:,})",
                flush=True,
            )

        writer.close()
        writer = None
        if row_count != expected_rows:
            raise RuntimeError(
                f"Incomplete BigQuery download: expected {expected_rows:,} rows, "
                f"received {row_count:,}."
            )
        metadata = pq.read_metadata(temporary_path)
        if metadata.num_rows != expected_rows:
            raise RuntimeError(
                f"Parquet verification failed: expected {expected_rows:,}, "
                f"found {metadata.num_rows:,}."
            )
        report = {
            "source_id": stem,
            "dataset": dataset,
            "source_table": f"{TABLE}.isolates",
            "query_job_id": job.job_id,
            "query_location": job.location,
            "query_cache_hit": bool(job.cache_hit),
            "snapshot_date": snapshot_date,
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
            "project_id": project,
            "row_count": int(metadata.num_rows),
            "bigquery_total_rows": expected_rows,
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
            "retrieval_method": "BigQuery REST paginated RowIterator",
            "page_size": page_size,
            "licence_note": (
                "NCBI Pathogen Detection public data; verify current upstream terms "
                "before redistribution."
            ),
        }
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
        help="Required for new actual queries; maximum bytes billed per query.",
    )
    parser.add_argument(
        "--resume-job-id",
        help="Recover an already completed BigQuery job instead of submitting a new query. "
        "Use with one dataset only.",
    )
    parser.add_argument(
        "--page-size",
        type=int,
        default=5000,
        help="BigQuery REST page size (default: 5000).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Estimate bytes processed without downloading records.",
    )
    args = parser.parse_args()
    if not args.project.strip():
        parser.error("Set GCP_PROJECT_ID or pass --project.")
    try:
        date.fromisoformat(args.snapshot_date)
    except ValueError:
        parser.error("--snapshot-date must be YYYY-MM-DD")
    if args.resume_job_id and args.dataset == "both":
        parser.error("--resume-job-id requires --dataset isolates or --dataset ast.")
    if not args.dry_run and not args.resume_job_id and args.maximum_bytes_billed is None:
        parser.error("--maximum-bytes-billed is required for new extraction queries.")
    if args.maximum_bytes_billed is not None and args.maximum_bytes_billed <= 0:
        parser.error("--maximum-bytes-billed must be positive.")
    if args.page_size < 1:
        parser.error("--page-size must be positive.")

    datasets = ("isolates", "ast") if args.dataset == "both" else (args.dataset,)
    for dataset in datasets:
        extract(
            dataset,
            args.project.strip(),
            args.output_dir,
            args.snapshot_date,
            args.maximum_bytes_billed,
            dry_run=args.dry_run,
            resume_job_id=args.resume_job_id,
            page_size=args.page_size,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
