#!/usr/bin/env python3
"""Register a real raw dataset snapshot in docs/source_manifest.csv with SHA-256 provenance."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _count_rows(path: Path) -> int:
    suffix = path.suffix.lower()
    if suffix == ".parquet":
        import pyarrow.parquet as pq

        return int(pq.read_metadata(path).num_rows)
    if suffix in {".csv", ".tsv"}:
        delimiter = "\t" if suffix == ".tsv" else ","
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, delimiter=delimiter)
            next(reader, None)
            return sum(1 for row in reader if any(cell.strip() for cell in row))
    if suffix == ".jsonl":
        with path.open(encoding="utf-8") as handle:
            return sum(1 for line in handle if line.strip())
    raise ValueError(f"Unsupported raw file extension for automatic row count: {path.suffix}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-file", type=Path, required=True, help="Path to raw snapshot file")
    parser.add_argument("--source-id", required=True, help="Unique source identifier")
    parser.add_argument("--source-url", required=True, help="Official upstream URL or query note")
    parser.add_argument("--release-version", required=True, help="Upstream release/snapshot ID")
    parser.add_argument("--licence", required=True, help="Exact licence text from source page")
    parser.add_argument("--notes", default="", help="Optional acquisition/filter notes")
    parser.add_argument("--row-count", type=int, default=None, help="Override auto row count")
    parser.add_argument(
        "--manifest",
        type=Path,
        default=ROOT / "docs" / "source_manifest.csv",
        help="Target provenance manifest CSV",
    )
    args = parser.parse_args()

    for item in (str(ROOT), str(ROOT / "src")):
        if item not in sys.path:
            sys.path.insert(0, item)

    from amr_platform.ingestion.provenance import (
        detect_synthetic_inputs,
        record_source_manifest,
    )

    if args.raw_file.is_symlink():
        parser.error(f"Refusing symlinked raw file: {args.raw_file}")
    raw_path = args.raw_file.resolve()
    if not raw_path.is_file():
        parser.error(f"Raw file does not exist: {raw_path}")

    synthetic = detect_synthetic_inputs([raw_path])
    if synthetic:
        parser.error(f"Refusing to register synthetic fixture in source_manifest: {raw_path}")

    row_count = args.row_count if args.row_count is not None else _count_rows(raw_path)
    entry = record_source_manifest(
        args.manifest,
        source_id=args.source_id,
        source_url=args.source_url,
        release_version=args.release_version,
        licence=args.licence,
        raw_file=raw_path,
        row_count=row_count,
        notes=args.notes,
    )
    print(json.dumps(entry, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
