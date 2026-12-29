#!/usr/bin/env python3
"""Download a filtered NCBI isolates Parquet cohort from Google BigQuery Sandbox.

Requires optional `google-cloud-bigquery` package and an explicit GCP project ID
passed via `--project` or `GCP_PROJECT_ID` (never hardcoded in source).
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

import pyarrow.parquet as pq


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project",
        default=os.environ.get("GCP_PROJECT_ID", ""),
        help="Google Cloud project ID (or set GCP_PROJECT_ID).",
    )
    parser.add_argument(
        "--table",
        default=os.environ.get("GCP_NCBI_TABLE", ""),
        help="Fully qualified BigQuery table ID (project.dataset.table).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/raw/ncbi/ncbi_isolates_phase0_50k.parquet"),
        help="Destination Parquet path.",
    )
    parser.add_argument("--expected-rows", type=int, default=50_000)
    args = parser.parse_args()

    if not args.project.strip() or not args.table.strip():
        parser.error("Provide --project (or GCP_PROJECT_ID) and --table (or GCP_NCBI_TABLE).")

    from google.cloud import bigquery

    args.output.parent.mkdir(parents=True, exist_ok=True)
    client = bigquery.Client(project=args.project.strip())
    table = client.get_table(args.table.strip())
    print(f"Source table: {args.table} ({table.num_rows:,} rows)")

    if args.expected_rows and table.num_rows != args.expected_rows:
        raise RuntimeError(
            f"Expected {args.expected_rows:,} rows, found {table.num_rows:,}"
        )

    arrow_table = client.list_rows(table).to_arrow(create_bqstorage_client=False)
    pq.write_table(arrow_table, args.output, compression="snappy")

    verified_rows = pq.ParquetFile(args.output).metadata.num_rows
    if args.expected_rows and verified_rows != args.expected_rows:
        raise RuntimeError(f"Parquet verification failed: {verified_rows:,} rows")

    print(
        f"DOWNLOAD SUCCESSFUL: {verified_rows:,} rows -> {args.output.resolve()} "
        f"({args.output.stat().st_size / (1024**2):.2f} MB)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
