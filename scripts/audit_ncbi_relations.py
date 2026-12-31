#!/usr/bin/env python3
"""Reconcile complete NCBI isolate and AST Parquet snapshots without dropping AST rows."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def classify_assembly_link(assembly_accession: str | None, assembly_exists: bool) -> str:
    """Return a transparent AST-to-isolate assembly linkage status."""
    if not assembly_accession:
        return "unmatched_no_asm_acc"
    if assembly_exists:
        return "matched_by_asm_acc"
    return "unmatched_assembly_not_in_isolates"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def audit_snapshots(
    isolates_path: Path,
    ast_path: Path,
    output_dir: Path,
    snapshot_date: str,
    batch_size: int = 10_000,
) -> dict[str, Any]:
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise RuntimeError("Install pyarrow in the project virtual environment.") from exc

    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    for path in (isolates_path, ast_path):
        if not path.is_file():
            raise FileNotFoundError(path)

    output_dir.mkdir(parents=True, exist_ok=True)
    classified_path = (
        output_dir / f"ncbi_ast_{snapshot_date.replace('-', '')}_assembly_linked.parquet"
    )
    report_path = output_dir / f"ncbi_relational_audit_{snapshot_date.replace('-', '')}.json"
    if classified_path.exists() or report_path.exists():
        raise FileExistsError("Refusing to overwrite an existing relational audit output.")

    isolate_file = pq.ParquetFile(isolates_path)
    ast_file = pq.ParquetFile(ast_path)
    isolate_names = set(isolate_file.schema_arrow.names)
    ast_names = set(ast_file.schema_arrow.names)
    if "asm_acc" not in isolate_names or not {"asm_acc", "target_acc"}.issubset(ast_names):
        raise ValueError("Both snapshots must contain asm_acc; AST must also contain target_acc.")

    status_field = pa.field("assembly_link_status", pa.string(), nullable=True)
    output_schema = ast_file.schema_arrow.append(status_field)
    counts: Counter[str] = Counter()
    groups: Counter[str] = Counter()
    isolate_groups: Counter[str] = Counter()
    unmatched_targets: set[str] = set()
    total_isolate_rows = int(isolate_file.metadata.num_rows)
    total_ast_rows = int(ast_file.metadata.num_rows)

    with tempfile.TemporaryDirectory(prefix="ncbi_link_audit_") as temp_dir:
        db_path = Path(temp_dir) / "assemblies.sqlite"
        with closing(sqlite3.connect(db_path)) as connection:
            connection.execute("CREATE TABLE assemblies (asm_acc TEXT PRIMARY KEY)")
            for batch in isolate_file.iter_batches(
                batch_size=batch_size, columns=["asm_acc", "taxgroup_name"]
            ):
                values = ((value,) for value in batch.column(0).to_pylist() if value)
                for name in batch.column(1).to_pylist():
                    isolate_groups[name or "__NULL__"] += 1
                connection.executemany(
                    "INSERT OR IGNORE INTO assemblies (asm_acc) VALUES (?)", values
                )
            connection.commit()

            writer = pq.ParquetWriter(classified_path, output_schema, compression="zstd")
            try:
                for batch in ast_file.iter_batches(batch_size=batch_size):
                    table = pa.Table.from_batches([batch])
                    records = table.to_pylist()
                    statuses: list[str] = []
                    for row in records:
                        accession = row.get("asm_acc")
                        exists = False
                        if accession:
                            exists = (
                                connection.execute(
                                    "SELECT 1 FROM assemblies WHERE asm_acc = ? LIMIT 1",
                                    (accession,),
                                ).fetchone()
                                is not None
                            )
                        status = classify_assembly_link(accession, exists)
                        statuses.append(status)
                        counts[status] += 1
                        group = row.get("taxgroup_name") or "__NULL__"
                        groups[group] += 1
                        if status != "matched_by_asm_acc" and row.get("target_acc"):
                            unmatched_targets.add(str(row["target_acc"]))
                    table = table.append_column(
                        "assembly_link_status", pa.array(statuses, type=pa.string())
                    )
                    writer.write_table(table)
            finally:
                writer.close()

    classified_rows = int(pq.read_metadata(classified_path).num_rows)
    if classified_rows != total_ast_rows:
        classified_path.unlink(missing_ok=True)
        raise RuntimeError(
            f"AST classification row mismatch: expected {total_ast_rows}, got {classified_rows}."
        )

    report = {
        "audit_id": f"ncbi_relational_audit_{snapshot_date.replace('-', '')}",
        "snapshot_date": snapshot_date,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "isolates_file": str(isolates_path),
        "isolates_sha256": sha256_file(isolates_path),
        "isolates_rows": total_isolate_rows,
        "ast_file": str(ast_path),
        "ast_sha256": sha256_file(ast_path),
        "ast_rows": total_ast_rows,
        "ast_classified_file": str(classified_path),
        "ast_classified_sha256": sha256_file(classified_path),
        "ast_classified_rows": classified_rows,
        "assembly_link_status_counts": dict(sorted(counts.items())),
        "isolate_taxonomic_group_count": len(isolate_groups),
        "isolate_taxonomic_group_counts": dict(sorted(isolate_groups.items())),
        "unmatched_distinct_target_count": len(unmatched_targets),
        "ast_taxonomic_group_counts": dict(sorted(groups.items())),
        "all_ast_rows_preserved": classified_rows == total_ast_rows,
        "interpretation": (
            "AST observations without assembly accessions are retained and labelled "
            "unmatched_no_asm_acc; they are not treated as extraction failures."
        ),
    }
    temporary_report = report_path.with_name(f".{report_path.name}.tmp")
    temporary_report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    temporary_report.replace(report_path)
    print(json.dumps(report, indent=2))
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--isolates", type=Path, required=True)
    parser.add_argument("--ast", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw/ncbi"))
    parser.add_argument("--snapshot-date", required=True, help="YYYY-MM-DD")
    parser.add_argument("--batch-size", type=int, default=10_000)
    args = parser.parse_args()
    try:
        datetime.strptime(args.snapshot_date, "%Y-%m-%d")
    except ValueError:
        parser.error("--snapshot-date must be YYYY-MM-DD")
    audit_snapshots(args.isolates, args.ast, args.output_dir, args.snapshot_date, args.batch_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
