"""Normalize NCBI Pathogen Detection Isolates Browser Parquet into Silver tables."""

from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

NESTED_FIELDS = {
    "AMR_genotypes",
    "AMR_genotypes_core",
    "virulence_genotypes",
    "stress_genotypes",
    "AST_phenotypes",
    "isolate_identifiers",
    "computed_types",
}
COUNT_PAIRS = {
    "AMR_genotypes": "number_amr_genes",
    "AMR_genotypes_core": "number_core_amr_genes",
    "virulence_genotypes": "number_virulence_genes",
    "stress_genotypes": "number_stress_genes",
}
PROVENANCE_FIELDS = [
    pa.field("data_source", pa.string(), nullable=False),
    pa.field("source_release", pa.string(), nullable=False),
    pa.field("source_file_sha256", pa.string(), nullable=False),
    pa.field("extracted_at_utc", pa.string(), nullable=False),
]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _records_schema(fields: list[pa.Field]) -> pa.Schema:
    return pa.schema(fields + PROVENANCE_FIELDS)


def _with_provenance(record: dict[str, Any], provenance: dict[str, str]) -> dict[str, Any]:
    return {**record, **provenance}


def _list_value(value: Any, field: str, row_number: int) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    # Arrow's to_pylist() normally returns lists. This fallback supports callers
    # passing numpy arrays without making numpy a runtime dependency.
    if type(value).__module__.startswith("numpy") and hasattr(value, "tolist"):
        converted = value.tolist()
        if isinstance(converted, list):
            return converted
    raise ValueError(f"Row {row_number}: {field} must be a list, got {type(value).__name__}")


def _validate_count_pairs(rows: list[dict[str, Any]]) -> None:
    for row_number, row in enumerate(rows, start=1):
        for nested_field, count_field in COUNT_PAIRS.items():
            values = _list_value(row.get(nested_field), nested_field, row_number)
            expected = row.get(count_field)
            if expected is not None and int(expected) != len(values):
                raise ValueError(
                    f"Row {row_number} ({row.get('asm_acc')}): {count_field}={expected} "
                    f"but {nested_field} contains {len(values)} records"
                )


def _validate_nested_record(
    item: Any, required: tuple[str, ...], field: str, asm_acc: str
) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise ValueError(f"{field} for {asm_acc} contains non-object record: {item!r}")
    missing = [key for key in required if key not in item]
    if missing:
        raise ValueError(f"{field} for {asm_acc} is missing keys: {missing}")
    return item


def build_ncbi_isolates_browser_silver(
    input_path: str | Path,
    output_dir: str | Path,
    *,
    source_release: str,
    data_source: str = "NCBI_PATHOGEN_DETECTION_ISOLATES_BROWSER",
    cohort_id: str = "who-relevant-50k-phase0",
    sampling_method: str = "deterministic_hash_rank_5000_per_taxgroup",
    expected_isolates: int | None = 50_000,
) -> dict[str, Any]:
    """Create eight immutable Silver Parquet tables from the NCBI isolates export.

    The destination must not already exist. All tables are staged and then
    published together by a directory rename. Duplicate nested annotations are
    deliberately retained; no biological deduplication is performed here.
    """
    source = Path(input_path).expanduser().resolve()
    destination = Path(output_dir).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"NCBI Bronze Parquet not found: {source}")
    if source == destination or source in destination.parents:
        raise ValueError("Output directory must not be the Bronze input or its parent")
    if not source_release.strip() or not data_source.strip() or not cohort_id.strip():
        raise ValueError("source_release, data_source and cohort_id must be non-empty")
    if destination.exists():
        raise FileExistsError(f"Silver output already exists; refusing overwrite: {destination}")

    table = pq.read_table(source)
    required_columns = {
        "asm_acc",
        "taxgroup_name",
        *COUNT_PAIRS.keys(),
        *COUNT_PAIRS.values(),
    }
    missing = sorted(required_columns - set(table.column_names))
    if missing:
        raise ValueError(f"NCBI Isolates Browser export is missing required columns: {missing}")

    rows = table.to_pylist()
    if expected_isolates is not None and len(rows) != expected_isolates:
        raise ValueError(f"Expected {expected_isolates} isolates, found {len(rows)}")
    if not rows:
        raise ValueError("NCBI Isolates Browser export is empty")

    assembly_ids = [row.get("asm_acc") for row in rows]
    if any(not isinstance(value, str) or not value.strip() for value in assembly_ids):
        raise ValueError("Every cohort isolate must have a non-empty asm_acc")
    if len(set(assembly_ids)) != len(assembly_ids):
        raise ValueError("Duplicate asm_acc values found; refusing to build Silver")
    _validate_count_pairs(rows)

    source_hash = _sha256(source)
    extracted_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    provenance = {
        "data_source": data_source,
        "source_release": source_release,
        "source_file_sha256": source_hash,
        "extracted_at_utc": extracted_at,
    }
    metadata = {
        **provenance,
        "source_system": "NCBI Pathogen Detection Isolates Browser",
        "source_table": "ncbi-pathogen-detect.pdbrowser.isolates",
        "cohort_id": cohort_id,
        "sampling_method": sampling_method,
        "bronze_file": source.name,
        "silver_transform": "ncbi_isolates_browser_v1",
    }

    # Isolate-level table retains every original scalar source column, including
    # all zero-hit isolates and source summary counts. Nested fields are exploded
    # into their own tables below.
    isolate_fields = [field for field in table.schema if field.name not in NESTED_FIELDS]
    isolate_schema = _records_schema(isolate_fields)
    isolate_records = [
        _with_provenance({field.name: row.get(field.name) for field in isolate_fields}, provenance)
        for row in rows
    ]

    asm_context = ("asm_acc", "biosample_acc", "taxgroup_name", "scientific_name", "taxid")
    amr_records: list[dict[str, Any]] = []
    core_records: list[dict[str, Any]] = []
    virulence_records: list[dict[str, Any]] = []
    stress_records: list[dict[str, Any]] = []
    ast_records: list[dict[str, Any]] = []
    identifier_records: list[dict[str, Any]] = []
    computed_records: list[dict[str, Any]] = []

    for row_number, row in enumerate(rows, start=1):
        asm_acc = row["asm_acc"]
        context = {key: row.get(key) for key in asm_context}

        for item in _list_value(row.get("AMR_genotypes"), "AMR_genotypes", row_number):
            item = _validate_nested_record(
                item, ("element", "method", "plus"), "AMR_genotypes", asm_acc
            )
            amr_records.append(_with_provenance({**context, **item}, provenance))

        for raw in _list_value(row.get("AMR_genotypes_core"), "AMR_genotypes_core", row_number):
            if not isinstance(raw, str) or "=" not in raw:
                raise ValueError(f"Invalid AMR_genotypes_core record for {asm_acc}: {raw!r}")
            element, separator, method = raw.rpartition("=")
            if not separator or not element or not method:
                raise ValueError(f"Invalid AMR_genotypes_core record for {asm_acc}: {raw!r}")
            core_records.append(
                _with_provenance(
                    {**context, "element": element, "method": method, "source_value": raw},
                    provenance,
                )
            )

        for field, target, required in (
            ("virulence_genotypes", virulence_records, ("element", "method")),
            ("stress_genotypes", stress_records, ("element", "method")),
        ):
            for item in _list_value(row.get(field), field, row_number):
                item = _validate_nested_record(item, required, field, asm_acc)
                target.append(_with_provenance({**context, **item}, provenance))

        for item in _list_value(row.get("AST_phenotypes"), "AST_phenotypes", row_number):
            item = _validate_nested_record(
                item, ("phenotype", "antibiotic"), "AST_phenotypes", asm_acc
            )
            ast_records.append(_with_provenance({**context, **item}, provenance))

        for ordinal, identifier in enumerate(
            _list_value(row.get("isolate_identifiers"), "isolate_identifiers", row_number), start=1
        ):
            if identifier is None or not str(identifier).strip():
                raise ValueError(f"Empty isolate identifier for {asm_acc}")
            identifier_records.append(
                _with_provenance(
                    {**context, "identifier": str(identifier), "identifier_ordinal": ordinal},
                    provenance,
                )
            )

        computed = row.get("computed_types")
        if computed is not None:
            if not isinstance(computed, dict):
                raise ValueError(f"computed_types for {asm_acc} must be an object or null")
            if computed:
                computed_records.append(_with_provenance({**context, **computed}, provenance))

    schemas_and_records: dict[str, tuple[pa.Schema, list[dict[str, Any]]]] = {
        "ncbi_isolates": (isolate_schema, isolate_records),
        "ncbi_amr_findings": (
            _records_schema(
                [
                    *[
                        pa.field(
                            key,
                            table.schema.field(key).type
                            if key in table.column_names
                            else pa.string(),
                        )
                        for key in asm_context
                    ],
                    pa.field("element", pa.string()),
                    pa.field("method", pa.string()),
                    pa.field("plus", pa.bool_()),
                ]
            ),
            amr_records,
        ),
        "ncbi_core_amr_findings": (
            _records_schema(
                [
                    *[
                        pa.field(
                            key,
                            table.schema.field(key).type
                            if key in table.column_names
                            else pa.string(),
                        )
                        for key in asm_context
                    ],
                    pa.field("element", pa.string()),
                    pa.field("method", pa.string()),
                    pa.field("source_value", pa.string()),
                ]
            ),
            core_records,
        ),
        "ncbi_virulence_findings": (
            _records_schema(
                [
                    *[
                        pa.field(
                            key,
                            table.schema.field(key).type
                            if key in table.column_names
                            else pa.string(),
                        )
                        for key in asm_context
                    ],
                    pa.field("element", pa.string()),
                    pa.field("method", pa.string()),
                ]
            ),
            virulence_records,
        ),
        "ncbi_stress_findings": (
            _records_schema(
                [
                    *[
                        pa.field(
                            key,
                            table.schema.field(key).type
                            if key in table.column_names
                            else pa.string(),
                        )
                        for key in asm_context
                    ],
                    pa.field("element", pa.string()),
                    pa.field("method", pa.string()),
                ]
            ),
            stress_records,
        ),
        "ncbi_ast_phenotypes": (
            _records_schema(
                [
                    *[
                        pa.field(
                            key,
                            table.schema.field(key).type
                            if key in table.column_names
                            else pa.string(),
                        )
                        for key in asm_context
                    ],
                    pa.field("phenotype", pa.string()),
                    pa.field("antibiotic", pa.string()),
                ]
            ),
            ast_records,
        ),
        "ncbi_isolate_identifiers": (
            _records_schema(
                [
                    *[
                        pa.field(
                            key,
                            table.schema.field(key).type
                            if key in table.column_names
                            else pa.string(),
                        )
                        for key in asm_context
                    ],
                    pa.field("identifier", pa.string()),
                    pa.field("identifier_ordinal", pa.int32()),
                ]
            ),
            identifier_records,
        ),
        "ncbi_computed_types": (
            _records_schema(
                [
                    *[
                        pa.field(
                            key,
                            table.schema.field(key).type
                            if key in table.column_names
                            else pa.string(),
                        )
                        for key in asm_context
                    ],
                    pa.field("antigen_formula", pa.string()),
                    pa.field("serotype", pa.string()),
                ]
            ),
            computed_records,
        ),
    }

    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{destination.name}.staging-", dir=destination.parent))
    try:
        counts: dict[str, int] = {}
        for name, (schema, records) in schemas_and_records.items():
            arrow_table = pa.Table.from_pylist(records, schema=schema)
            encoded_metadata = {
                key.encode(): str(value).encode() for key, value in metadata.items()
            }
            arrow_table = arrow_table.replace_schema_metadata(encoded_metadata)
            pq.write_table(arrow_table, staging / f"{name}.parquet", compression="snappy")
            counts[name] = arrow_table.num_rows

        # Verify written Parquet counts before publishing the complete directory.
        for name, expected_count in counts.items():
            actual_count = pq.ParquetFile(staging / f"{name}.parquet").metadata.num_rows
            if actual_count != expected_count:
                raise RuntimeError(
                    f"Post-write row-count mismatch for {name}: {actual_count} != {expected_count}"
                )

        try:
            os.rename(staging, destination)
        except FileExistsError:
            raise FileExistsError(
                f"Silver output appeared during build; refusing overwrite: {destination}"
            ) from None
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise

    return {
        "output_dir": str(destination),
        "source_file_sha256": source_hash,
        "data_source": data_source,
        "source_release": source_release,
        "cohort_id": cohort_id,
        "tables": counts,
    }
