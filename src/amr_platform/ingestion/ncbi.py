"""Normalize local NCBI Pathogen Detection / MicroBIGG-E CSV exports.

The source export must be downloaded from the official NCBI interface or BigQuery Sandbox.
Header aliases are deliberately explicit; unknown columns are not silently guessed.
Supports BigQuery pdbrowser.isolates / pdbrowser.microbigge columns (target_acc,
scientific_name, start_on_contig, end_on_contig, type='AMR', class/subclass).
"""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ISOLATE_ALIASES = {
    "isolate_id": (
        "target_acc",
        "isolate_id",
        "isolate",
        "sample_id",
        "biosample_acc",
        "biosample",
    ),
    "organism_name": ("organism_name", "scientific_name", "organism", "species", "taxgroup_name"),
    "biosample_acc": ("biosample_acc", "biosample", "biosample_accession"),
    "asm_acc": ("asm_acc", "assembly_accession", "assembly", "genome_assembly"),
    "date_precision": ("date_precision",),
    "isolation_type": ("isolation_type", "isolate_type"),
    "country_code": ("country_code", "country_iso3", "geo_loc_name"),
    "country_name_raw": ("country_name_raw", "geo_loc_name", "country"),
    "collection_date": ("collection_date", "collectiondate", "date"),
    "collection_year": ("collection_year", "year"),
    "isolation_source": ("isolation_source", "host", "source"),
    "source_accession": ("source_accession", "target_acc", "accession", "genbank_accession"),
    "amrfinderplus_version": ("amrfinderplus_version",),
    "refgene_db_version": ("refgene_db_version",),
}
FINDING_ALIASES = {
    "isolate_id": ("target_acc", "isolate_id", "sample_id", "biosample_acc", "biosample"),
    "biosample_acc": ("biosample_acc", "biosample", "biosample_accession"),
    "asm_acc": ("asm_acc", "assembly_accession", "assembly"),
    "contig_acc": ("contig_acc", "contig", "sequence_id"),
    "contig_start": ("contig_start", "start_on_contig", "start"),
    "contig_stop": ("contig_stop", "end_on_contig", "stop_on_contig", "stop", "end"),
    "finding_type": ("finding_type", "type"),
    "element_type": ("element_type", "element_class", "class"),
    "scope": ("scope",),
    "gene_symbol": ("gene_symbol", "element_symbol", "gene"),
    "mutation": ("mutation", "allele"),
    "drug_class": ("drug_class", "class"),
    "drug_subclass": ("drug_subclass", "subclass"),
    "antimicrobial": ("antimicrobial", "drug"),
    "phenotype_result": ("phenotype_result", "phenotype"),
    "evidence_method": ("evidence_method", "method"),
    "pct_coverage_ref": (
        "pct_coverage_ref",
        "pct_coverage_of_reference",
        "% coverage of reference",
        "coverage",
    ),
    "pct_identity_ref": (
        "pct_identity_ref",
        "pct_identity_to_reference",
        "% identity to reference",
        "identity",
    ),
    "isolation_type": ("isolation_type",),
}
_MICROBIGGE_ELEMENT_TYPES = {"amr", "stress", "virulence"}


def _lookup(raw: dict[str, str]) -> dict[str, str]:
    return {key.strip().casefold(): (value or "").strip() for key, value in raw.items() if key}


def _map(raw: dict[str, str], aliases: dict[str, tuple[str, ...]]) -> dict[str, str | None]:
    source = _lookup(raw)
    return {
        field: next((source[a] for a in names if source.get(a)), None)
        for field, names in aliases.items()
    }


def _normalize_microbigge_finding(raw: dict[str, str], row: dict[str, Any]) -> None:
    """Translate BigQuery MicroBIGG-E type/subtype/class columns into canonical fields."""
    source = _lookup(raw)
    raw_type = (source.get("type") or "").casefold()
    raw_subtype = (source.get("subtype") or "").casefold()
    if not source.get("finding_type") and raw_type in _MICROBIGGE_ELEMENT_TYPES:
        row["element_type"] = raw_type.upper()
        row["finding_type"] = "mutation" if raw_subtype == "point" else "gene"
        if source.get("class"):
            row["drug_class"] = source["class"]
        if source.get("subclass"):
            row["drug_subclass"] = source["subclass"]


def _integer(value: str | None, field: str) -> int | None:
    if not value:
        return None
    try:
        result = int(value)
    except ValueError as exc:
        raise ValueError(f"{field} must be an integer") from exc
    if result < 0:
        raise ValueError(f"{field} cannot be negative")
    return result


def _number(value: str | None, field: str) -> float | None:
    if not value:
        return None
    try:
        result = float(value)
    except ValueError as exc:
        raise ValueError(f"{field} must be numeric") from exc
    if not 0 <= result <= 100:
        raise ValueError(f"{field} must be between 0 and 100")
    return result


def _write(
    input_path: Path,
    output_path: Path,
    aliases: dict[str, tuple[str, ...]],
    required: tuple[str, ...],
    source_release: str,
    kind: str,
) -> dict[str, Any]:
    source, output = Path(input_path), Path(output_path)
    if not source.is_file():
        raise FileNotFoundError(source)
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    with source.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"NCBI {kind} export has no header")
        for line, raw in enumerate(reader, start=2):
            row = _map(raw, aliases)
            if kind == "findings":
                _normalize_microbigge_finding(raw, row)
            missing = [field for field in required if not row.get(field)]
            if missing:
                raise ValueError(f"NCBI {kind} row {line}: missing required fields {missing}")
            if kind == "findings":
                row["finding_type"] = str(row["finding_type"]).casefold()
                if row["finding_type"] not in {"gene", "mutation", "phenotype", "other"}:
                    raise ValueError(f"NCBI findings row {line}: unsupported finding_type")
                row["contig_start"] = _integer(row["contig_start"], "contig_start")
                row["contig_stop"] = _integer(row["contig_stop"], "contig_stop")
                row["pct_coverage_ref"] = _number(row["pct_coverage_ref"], "pct_coverage_ref")
                row["pct_identity_ref"] = _number(row["pct_identity_ref"], "pct_identity_ref")
            else:
                row["collection_year"] = _integer(row["collection_year"], "collection_year")
            row.update(
                {
                    "data_source": "NCBI_Pathogen_Detection",
                    "source_release": source_release.strip(),
                    "ingested_at": datetime.now(timezone.utc).isoformat(),
                }
            )
            rows.append(row)
    if not rows:
        raise ValueError(f"NCBI {kind} export contains no data rows")
    with output.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return {"rows": len(rows), "output": str(output), "source_release": source_release}


def normalize_ncbi_isolates(
    input_path: Path, output_path: Path, *, source_release: str = "unspecified"
) -> dict[str, Any]:
    """Emit one canonical row per isolate."""
    return _write(
        Path(input_path),
        Path(output_path),
        ISOLATE_ALIASES,
        ("isolate_id", "organism_name"),
        source_release,
        "isolates",
    )


def normalize_ncbi_findings(
    input_path: Path, output_path: Path, *, source_release: str = "unspecified"
) -> dict[str, Any]:
    """Emit one canonical row per gene, mutation, phenotype or other finding."""
    return _write(
        Path(input_path),
        Path(output_path),
        FINDING_ALIASES,
        ("isolate_id", "finding_type"),
        source_release,
        "findings",
    )
