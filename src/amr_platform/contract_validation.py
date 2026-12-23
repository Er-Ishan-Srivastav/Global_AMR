"""JSON Schema validation for the shared starter-kit fixtures."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from amr_platform.config import PROJECT_ROOT

CONTRACT_SPECS = [
    ("who_glass.schema.json", None, "contracts/mock/silver/who_glass.jsonl"),
    ("ncbi_isolates.schema.json", None, "contracts/mock/silver/ncbi_isolates.jsonl"),
    ("ncbi_amr_findings.schema.json", None, "contracts/mock/silver/ncbi_amr_findings.jsonl"),
    ("gold_tables.schema.json", "clinical_trend", "contracts/mock/gold/clinical_trend.jsonl"),
    (
        "gold_tables.schema.json",
        "genomic_gene_summary",
        "contracts/mock/gold/genomic_gene_summary.jsonl",
    ),
    ("gold_tables.schema.json", "data_coverage", "contracts/mock/gold/data_coverage.jsonl"),
    ("gold_anomaly_signals.schema.json", None, "contracts/mock/gold/gold_anomaly_signals.jsonl"),
    ("gold_forecast.schema.json", None, "contracts/mock/gold/gold_forecast.jsonl"),
    (
        "optional_wastewater_association.schema.json",
        None,
        "contracts/mock/optional/optional_wastewater_association.jsonl",
    ),
    ("gold_gene_sharing.schema.json", None, "contracts/mock/gold/gold_gene_sharing.jsonl"),
    (
        "gold_contig_cooccurrence.schema.json",
        None,
        "contracts/mock/gold/gold_contig_cooccurrence.jsonl",
    ),
]
CSV_SPECS = [
    ("data/sample/who_glass_clinical.csv", "who_glass.schema.json"),
    ("data/sample/ncbi_isolates.csv", "ncbi_isolates.schema.json"),
    ("data/sample/ncbi_amr_findings.csv", "ncbi_amr_findings.schema.json"),
]
FORMAT_CHECKER = FormatChecker()


def _load_schema(root: Path, schema_name: str, definition: str | None = None) -> dict[str, Any]:
    schema_path = root / "contracts" / schema_name
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    if definition is not None:
        schema = schema["definitions"][definition]
        Draft202012Validator.check_schema(schema)
    return schema


def _validator(schema: dict[str, Any]) -> Draft202012Validator:
    return Draft202012Validator(schema, format_checker=FORMAT_CHECKER)


def _jsonl_records(path: Path):
    with path.open(encoding="utf-8") as handle:
        for line_number, raw in enumerate(handle, start=1):
            if raw.strip():
                yield line_number, json.loads(raw)


def _coerce_csv_row(row: dict[str, str], schema: dict[str, Any]) -> dict[str, Any]:
    converted: dict[str, Any] = {}
    properties = schema.get("properties", {})
    for key, value in row.items():
        if value == "":
            converted[key] = None
            continue
        allowed_type = properties.get(key, {}).get("type")
        types = allowed_type if isinstance(allowed_type, list) else [allowed_type]
        if "integer" in types:
            converted[key] = int(value)
        elif "number" in types:
            converted[key] = float(value)
        else:
            converted[key] = value
    return converted


def validate_all_contract_fixtures(root: Path | None = None) -> list[str]:
    """Validate JSONL contract fixtures and source-shaped CSV samples; return check labels."""
    project_root = (root or PROJECT_ROOT).resolve()
    validated: list[str] = []

    for schema_name, definition, fixture_name in CONTRACT_SPECS:
        schema = _load_schema(project_root, schema_name, definition)
        validator = _validator(schema)
        fixture_path = project_root / fixture_name
        count = 0
        for line_number, instance in _jsonl_records(fixture_path):
            errors = sorted(validator.iter_errors(instance), key=lambda err: list(err.path))
            if errors:
                details = "; ".join(error.message for error in errors)
                raise ValueError(f"{fixture_name}:{line_number}: {details}")
            count += 1
        if count == 0:
            raise ValueError(f"Contract fixture contains no records: {fixture_name}")
        suffix = f"#{definition}" if definition else ""
        validated.append(f"{schema_name}{suffix}: {count} JSONL row(s)")

    for csv_name, schema_name in CSV_SPECS:
        schema = _load_schema(project_root, schema_name)
        validator = _validator(schema)
        csv_path = project_root / csv_name
        with csv_path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        if not rows:
            raise ValueError(f"Sample CSV contains no records: {csv_name}")
        for row_number, row in enumerate(rows, start=2):
            instance = _coerce_csv_row(row, schema)
            errors = sorted(validator.iter_errors(instance), key=lambda err: list(err.path))
            if errors:
                details = "; ".join(error.message for error in errors)
                raise ValueError(f"{csv_name}:{row_number}: {details}")
        validated.append(f"{schema_name} sample CSV: {len(rows)} row(s)")

    return validated
