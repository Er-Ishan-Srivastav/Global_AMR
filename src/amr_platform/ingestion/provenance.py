"""Source-file provenance checks and SHA-256 manifest helpers across CSV, JSONL, and Parquet."""

from __future__ import annotations

import csv
import hashlib
import json
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MANIFEST_FIELDS = (
    "source_id",
    "source_url",
    "release_version",
    "retrieval_date",
    "licence",
    "sha256",
    "row_count",
    "notes",
)

PROVENANCE_COLUMNS = frozenset({"data_source", "source_release", "reporting_status", "data_status"})
SYNTHETIC_MARKERS = frozenset(
    {"synthetic", "synthetic_fixture", "mock", "mock_fixture", "test_fixture"}
)


def _is_synthetic_value(value: Any) -> bool:
    normalized = str(value or "").strip().casefold().replace("-", "_").replace(" ", "_")
    return (
        normalized in SYNTHETIC_MARKERS
        or "synthetic" in normalized
        or normalized.startswith("mock_")
    )


def sha256_file(path: str | Path) -> str:
    """Compute hex SHA-256 checksum for an immutable raw snapshot."""
    target = Path(path)
    if not target.is_file():
        raise FileNotFoundError(target)
    digest = hashlib.sha256()
    with target.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def record_source_manifest(
    manifest_path: str | Path,
    *,
    source_id: str,
    source_url: str,
    release_version: str,
    licence: str,
    raw_file: str | Path,
    row_count: int,
    notes: str = "",
    retrieval_date: str | None = None,
) -> dict[str, Any]:
    """Append a verified raw-source record to docs/source_manifest.csv (no duplicates on sha256)."""
    manifest = Path(manifest_path)
    digest = sha256_file(raw_file)
    entry = {
        "source_id": source_id.strip(),
        "source_url": source_url.strip(),
        "release_version": release_version.strip(),
        "retrieval_date": retrieval_date or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "licence": licence.strip(),
        "sha256": digest,
        "row_count": str(row_count),
        "notes": notes.strip(),
    }
    existing_rows: list[dict[str, str]] = []
    if manifest.is_file():
        with manifest.open(encoding="utf-8", newline="") as handle:
            existing_rows = list(csv.DictReader(handle))
    for row in existing_rows:
        if row.get("source_id") == entry["source_id"] and row.get("sha256") == digest:
            return entry
    manifest.parent.mkdir(parents=True, exist_ok=True)
    write_header = not manifest.is_file() or manifest.stat().st_size == 0
    with manifest.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=MANIFEST_FIELDS)
        if write_header:
            writer.writeheader()
        writer.writerow(entry)
    return entry


def detect_synthetic_csv_inputs(paths: Iterable[str | Path]) -> list[str]:
    """Return CSV/TSV paths whose provenance columns explicitly mark them synthetic."""
    marked: list[str] = []
    for item in paths:
        path = Path(item)
        if not path.is_file():
            continue
        delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, delimiter=delimiter)
            if not reader.fieldnames:
                continue
            columns = {name.strip().casefold() for name in reader.fieldnames if name}
            selected = PROVENANCE_COLUMNS & columns
            for row in reader:
                for column in selected:
                    value = next(
                        (
                            val
                            for key, val in row.items()
                            if key and key.strip().casefold() == column
                        ),
                        None,
                    )
                    if _is_synthetic_value(value):
                        marked.append(str(path))
                        break
                if str(path) in marked:
                    break
    return marked


def _is_synthetic_jsonl(path: Path) -> bool:
    with path.open(encoding="utf-8-sig") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            if not isinstance(record, dict):
                continue
            for key, value in record.items():
                if str(key).strip().casefold() in PROVENANCE_COLUMNS and _is_synthetic_value(value):
                    return True
    return False


def _is_synthetic_parquet(path: Path) -> bool:
    import pyarrow.parquet as pq

    pf = pq.ParquetFile(path)
    meta = pf.schema_arrow.metadata or {}
    for key_bytes in (b"data_status", b"data_source", b"source_release"):
        val = meta.get(key_bytes, b"").decode("utf-8", errors="replace")
        if val and _is_synthetic_value(val):
            return True

    cols = [name for name in pf.schema_arrow.names if name.strip().casefold() in PROVENANCE_COLUMNS]
    if not cols:
        return False
    table = pf.read(columns=cols)
    for col_name in cols:
        for val in table.column(col_name).to_pylist():
            if val is not None and _is_synthetic_value(val):
                return True
    return False


def detect_synthetic_inputs(paths: Iterable[str | Path]) -> list[str]:
    """Return CSV, TSV, JSONL, or Parquet paths whose provenance metadata marks them synthetic."""
    marked: list[str] = []
    for item in paths:
        path = Path(item)
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        if suffix in {".csv", ".tsv"}:
            if detect_synthetic_csv_inputs([path]):
                marked.append(str(path))
        elif suffix == ".jsonl":
            if _is_synthetic_jsonl(path):
                marked.append(str(path))
        elif suffix == ".parquet":
            if _is_synthetic_parquet(path):
                marked.append(str(path))
    return marked
