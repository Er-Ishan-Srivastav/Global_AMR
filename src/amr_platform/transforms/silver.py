"""Typed, validated Silver transformations for NCBI isolate and finding datasets."""
from __future__ import annotations

import json
import os
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
from jsonschema import Draft202012Validator, FormatChecker

from amr_platform.config import PROJECT_ROOT

BRONZE_COLUMNS = {
    "_bronze_source_file",
    "_bronze_source_sha256",
    "_bronze_ingested_at",
}
INTEGER_FIELDS = {"collection_year", "contig_start", "contig_stop"}
NUMBER_FIELDS = {"pct_coverage_ref", "pct_identity_ref"}
NULLABLE_TEXT_FIELDS = {
    "biosample_acc", "asm_acc", "date_precision", "isolation_type",
    "country_code", "country_name_raw", "isolation_source", "source_accession",
    "amrfinderplus_version", "refgene_db_version", "contig_acc", "element_type",
    "scope", "gene_symbol", "mutation", "drug_class", "drug_subclass",
    "antimicrobial", "phenotype_result", "evidence_method",
}


def _schema(kind: str) -> Draft202012Validator:
    path = PROJECT_ROOT / "contracts" / f"ncbi_{kind}.schema.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(payload)
    return Draft202012Validator(payload, format_checker=FormatChecker())


def _metadata(table: pa.Table) -> dict[str, str]:
    raw = table.schema.metadata or {}
    return {key.decode(): value.decode() for key, value in raw.items()}


def _atomic_parquet(table: pa.Table, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(f"Silver output already exists; refusing overwrite: {output}")
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=f".{output.stem}.", suffix=".tmp.parquet",
            dir=output.parent, delete=False,
        ) as handle:
            temporary = Path(handle.name)
        pq.write_table(table, temporary, compression="snappy")
        try:
            os.link(temporary, output)
        except FileExistsError:
            raise FileExistsError(
                f"Silver output was created concurrently; refusing overwrite: {output}"
            ) from None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _normalise_record(
    raw: dict[str, Any], validator: Draft202012Validator, kind: str
) -> tuple[dict[str, Any] | None, str | None]:
    record = {key: value for key, value in raw.items() if key not in BRONZE_COLUMNS}
    for key, value in list(record.items()):
        if isinstance(value, str):
            value = value.strip()
            if value == "":
                value = None
        if key in INTEGER_FIELDS and value is not None:
            try:
                value = int(value)
            except (TypeError, ValueError):
                return None, f"invalid_integer:{key}"
        elif key in NUMBER_FIELDS and value is not None:
            try:
                value = float(value)
            except (TypeError, ValueError):
                return None, f"invalid_number:{key}"
        elif key in NULLABLE_TEXT_FIELDS and value is not None:
            value = str(value)
        record[key] = value

    if kind == "isolates":
        raw_date = record.get("collection_date")
        if raw_date is not None:
            try:
                record["collection_date"] = date.fromisoformat(str(raw_date)).isoformat()
            except ValueError:
                return None, "invalid_date:collection_date"
        year = record.get("collection_year")
        if year is None and record.get("collection_date"):
            record["collection_year"] = date.fromisoformat(
                record["collection_date"]
            ).year
        elif year is not None and record.get("collection_date"):
            if year != date.fromisoformat(record["collection_date"]).year:
                return None, "date_year_mismatch:collection_year"
    elif kind == "amr_findings":
        # Coordinates are one-based in source exports; preserve the source values.
        # Contract minimums are zero, so no coordinate-system conversion is implied.
        pass

    errors = sorted(
        validator.iter_errors(record),
        key=lambda error: (list(error.path), error.message),
    )
    if errors:
        return None, "contract:" + ";".join(
            f"{'.'.join(map(str, error.path))}:{error.message}" for error in errors
        )
    return record, None




def _write_records(
    records: list[dict[str, Any]],
    metadata: dict[str, str],
    empty_schema: pa.Schema | None = None,
) -> pa.Table:
    """Build a Silver Parquet table and preserve schemas for empty outputs."""
    if records:
        table = pa.Table.from_pylist(records)
    elif empty_schema is not None:
        table = pa.Table.from_pylist([], schema=empty_schema)
    else:
        table = pa.table({})

    encoded_metadata = {
        str(key).encode(): str(value).encode()
        for key, value in metadata.items()
    }
    return table.replace_schema_metadata(encoded_metadata)



def build_silver(
    isolates_bronze: str | Path,
    findings_bronze: str | Path,
    output_dir: str | Path,
) -> dict[str, Any]:
    """Build release-isolated canonical Silver Parquet and quarantine datasets.

    Valid isolates are retained regardless of assembly eligibility. Findings
    are retained only when their isolate and source release resolve consistently.
    Invalid/duplicate/orphan records are quarantined with explicit reasons.
    """
    isolate_path = Path(isolates_bronze).expanduser().resolve()
    finding_path = Path(findings_bronze).expanduser().resolve()
    destination = Path(output_dir).expanduser().resolve()
    if not isolate_path.is_file() or not finding_path.is_file():
        raise FileNotFoundError("Both Bronze isolate and AMR finding Parquet files are required")

    isolate_table = pq.read_table(isolate_path)
    finding_table = pq.read_table(finding_path)
    isolate_meta = _metadata(isolate_table)
    finding_meta = _metadata(finding_table)
    for key in ("data_source", "source_release"):
        if not isolate_meta.get(key) or isolate_meta.get(key) != finding_meta.get(key):
            raise ValueError(f"Bronze {key} metadata mismatch between isolate and finding inputs")

    release = isolate_meta["source_release"]
    data_source = isolate_meta["data_source"]
    iso_validator = _schema("isolates")
    finding_validator = _schema("amr_findings")

    isolates: list[dict[str, Any]] = []
    isolate_quarantine: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for row in isolate_table.to_pylist():
        normal, reason = _normalise_record(row, iso_validator, "isolates")
        if reason is None and normal is not None:
            if normal.get("source_release") != release:
                reason = "source_release_mismatch"
            elif normal.get("data_source") != data_source:
                reason = "data_source_mismatch"
            identifier = normal["isolate_id"]
            if reason is None and identifier in seen_ids:
                reason = "duplicate_isolate_id"
            elif reason is None:
                seen_ids.add(identifier)
                normal["assembly_eligible"] = bool(normal.get("asm_acc"))
                normal["assembly_eligibility_reason"] = (
                    None if normal["assembly_eligible"] else "missing_assembly_accession"
                )
                isolates.append(normal)
        if reason is not None:
            isolate_quarantine.append({**row, "_quarantine_reason": reason})

    valid_isolate_map = {row["isolate_id"]: row for row in isolates}
    findings: list[dict[str, Any]] = []
    finding_quarantine: list[dict[str, Any]] = []
    seen_findings: set[tuple[Any, ...]] = set()
    for row in finding_table.to_pylist():
        normal, reason = _normalise_record(row, finding_validator, "amr_findings")
        if reason is None and normal is not None:
            isolate = valid_isolate_map.get(normal["isolate_id"])
            if isolate is None:
                reason = "orphan_or_quarantined_isolate"
            elif normal.get("source_release") != release:
                reason = "source_release_mismatch"
            elif normal.get("data_source") != data_source:
                reason = "data_source_mismatch"
            elif normal.get("asm_acc") and normal.get("asm_acc") != isolate.get("asm_acc"):
                reason = "assembly_accession_mismatch"
            else:
                key = tuple(sorted(
                    (field, repr(value))
                    for field, value in normal.items()
                ))
                if key in seen_findings:
                    reason = "duplicate_finding"
                else:
                    seen_findings.add(key)
                    normal["is_amr_gene_finding"] = bool(
                        normal.get("finding_type") == "gene"
                        and (normal.get("element_type") or "").casefold() == "amr"
                        and normal.get("gene_symbol")
                    )
                    findings.append(normal)
        if reason is not None:
            finding_quarantine.append({**row, "_quarantine_reason": reason})

    metadata = {
        "data_source": data_source,
        "source_release": release,
        "silver_format_version": "1",
        "bronze_isolates_sha256": isolate_meta.get("source_sha256", ""),
        "bronze_findings_sha256": finding_meta.get("source_sha256", ""),
        "transformed_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_status": "synthetic" if data_source.upper() == "SYNTHETIC_FIXTURE" else "source",
    }

    isolate_quarantine_schema = (
        isolate_table.schema
        .remove_metadata()
        .append(pa.field("_quarantine_reason", pa.string()))
    )
    finding_quarantine_schema = (
        finding_table.schema
        .remove_metadata()
        .append(pa.field("_quarantine_reason", pa.string()))
    )

    outputs = {
        destination / "isolates.parquet": _write_records(isolates, metadata),
        destination / "amr_findings.parquet": _write_records(findings, metadata),
        destination / "quarantine" / "isolates.parquet": _write_records(
            isolate_quarantine, metadata, isolate_quarantine_schema
        ),
        destination / "quarantine" / "amr_findings.parquet": _write_records(
            finding_quarantine, metadata, finding_quarantine_schema
        ),
    }

    # Preflight all destinations before writing any output.
    existing = [str(path) for path in outputs if path.exists()]
    if existing:
        raise FileExistsError("Silver outputs already exist; refusing partial overwrite: " + ", ".join(existing))
    written: list[Path] = []
    try:
        for path, table in outputs.items():
            _atomic_parquet(table, path)
            written.append(path)
    except Exception:
        for path in written:
            path.unlink(missing_ok=True)
        raise

    return {
        "source_release": release,
        "data_source": data_source,
        "isolates": len(isolates),
        "findings": len(findings),
        "quarantined_isolates": len(isolate_quarantine),
        "quarantined_findings": len(finding_quarantine),
        "assembly_eligible_isolates": sum(row["assembly_eligible"] for row in isolates),
        "amr_gene_findings": sum(row["is_amr_gene_finding"] for row in findings),
        "output_dir": str(destination),
    }
