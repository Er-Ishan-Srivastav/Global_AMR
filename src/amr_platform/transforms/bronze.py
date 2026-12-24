"""Immutable source-aligned Bronze ingestion to local Parquet."""
from __future__ import annotations

import csv
import hashlib
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

BRONZE_METADATA_COLUMNS = (
    "_bronze_source_file",
    "_bronze_source_sha256",
    "_bronze_ingested_at",
)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_bronze(
    source_path: str | Path,
    output_path: str | Path,
    *,
    data_source: str,
    source_release: str,
) -> dict[str, Any]:
    """Ingest one CSV as immutable Parquet, preserving source values as strings.

    The output is created only if it does not already exist. Source columns are
    retained, while three namespaced columns record the source filename,
    SHA-256 and ingestion timestamp. This function does not normalize data,
    infer dates, validate domain contracts or determine isolate eligibility.
    """
    source = Path(source_path).expanduser().resolve()
    output = Path(output_path).expanduser().resolve()

    if not source.is_file():
        raise FileNotFoundError(f"Bronze source file not found: {source}")
    if source == output:
        raise ValueError("Source and output paths must be different")
    if output.suffix.lower() != ".parquet":
        raise ValueError("Bronze output_path must have a .parquet extension")
    if not data_source.strip():
        raise ValueError("data_source must be non-empty")
    if not source_release.strip():
        raise ValueError("source_release must be non-empty")
    if output.exists():
        raise FileExistsError(f"Bronze output already exists; refusing overwrite: {output}")

    source_hash = _sha256_file(source)
    ingested_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z"
    )

    with source.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames

        if not fieldnames:
            raise ValueError("Bronze source CSV must contain a header")
        if len(fieldnames) != len(set(fieldnames)):
            raise ValueError("Bronze source CSV contains duplicate column names")
        if any(name in BRONZE_METADATA_COLUMNS for name in fieldnames):
            raise ValueError("Source CSV uses reserved Bronze metadata column names")

        rows: list[dict[str, str]] = []
        for line_number, row in enumerate(reader, start=2):
            if None in row:
                raise ValueError(
                    f"Malformed CSV row {line_number}: more values than header columns"
                )
            if any(value is None for value in row.values()):
                raise ValueError(
                    f"Malformed CSV row {line_number}: fewer values than header columns"
                )

            # DictReader returns strings, including empty strings for blank cells.
            rows.append(
                {
                    **row,
                    "_bronze_source_file": source.name,
                    "_bronze_source_sha256": source_hash,
                    "_bronze_ingested_at": ingested_at,
                }
            )

    output_columns = [*fieldnames, *BRONZE_METADATA_COLUMNS]
    schema = pa.schema([pa.field(name, pa.string()) for name in output_columns])
    schema_metadata = {
        b"data_source": data_source.encode("utf-8"),
        b"source_release": source_release.encode("utf-8"),
        b"source_sha256": source_hash.encode("ascii"),
        b"bronze_ingested_at": ingested_at.encode("ascii"),
        b"bronze_format_version": b"1",
    }
    schema = schema.with_metadata(schema_metadata)
    table = pa.Table.from_pylist(rows, schema=schema)

    output.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            prefix=f".{output.stem}.",
            suffix=".tmp.parquet",
            dir=output.parent,
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)

        pq.write_table(table, temporary_path, compression="snappy")

        # Atomic create-if-absent on the same filesystem; never replace a release.
        try:
            os.link(temporary_path, output)
        except FileExistsError:
            raise FileExistsError(
                f"Bronze output was created concurrently; refusing overwrite: {output}"
            ) from None
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)

    return {
        "output_path": str(output),
        "row_count": table.num_rows,
        "column_count": table.num_columns,
        "source_file": source.name,
        "source_sha256": source_hash,
        "data_source": data_source,
        "source_release": source_release,
        "ingested_at": ingested_at,
    }