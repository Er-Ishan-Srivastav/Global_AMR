"""Source-file provenance checks and SHA-256 manifest helpers."""
from __future__ import annotations

import csv
import hashlib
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
    """Return paths whose provenance columns explicitly mark them synthetic.

    Only known provenance columns are inspected; arbitrary scientific values are not
    interpreted as provenance. Empty/missing files are left for their adapters to reject.
    """
    marked: list[str] = []
    marker_columns = {"data_source", "source_release", "reporting_status"}
    markers = {"synthetic", "synthetic_fixture", "mock", "mock_fixture", "test_fixture"}
    for item in paths:
        path = Path(item)
        if not path.is_file():
            continue
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                continue
            columns = {name.strip().casefold() for name in reader.fieldnames if name}
            selected = marker_columns & columns
            for row in reader:
                for column in selected:
                    value = next(
                        (
                            value
                            for key, value in row.items()
                            if key and key.strip().casefold() == column
                        ),
                        None,
                    )
                    normalized = (
                        (value or "").strip().casefold().replace("-", "_").replace(" ", "_")
                    )
                    if (
                        normalized in markers
                        or "synthetic" in normalized
                        or normalized.startswith("mock_")
                    ):
                        marked.append(str(path))
                        break
                if str(path) in marked:
                    break
    return marked
