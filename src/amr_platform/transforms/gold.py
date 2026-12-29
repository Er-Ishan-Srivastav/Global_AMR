"""Build separate clinical and genomic Gold marts from canonical inputs."""

from __future__ import annotations

import csv
import os
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from amr_platform.analytics.metrics import wilson_95_ci


def _read_csv(path: Path) -> list[dict[str, str]]:
    """Read CSV records and reject missing or duplicate headers."""
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"Clinical input has no CSV header: {path}")
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError(f"Clinical input has duplicate CSV headers: {path}")
        return list(reader)


def _int(value: Any, field: str, *, nullable: bool = False) -> int | None:
    """Convert a value to an integer without accepting booleans."""
    if value is None or (isinstance(value, str) and not value.strip()):
        if nullable:
            return None
        raise ValueError(f"{field} is required")
    if isinstance(value, bool):
        raise ValueError(f"{field} must be an integer")
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be an integer: {value!r}") from exc


def _validate_year(year: int, field: str = "year") -> int:
    """Accept historical years from 1900 through next calendar year."""
    current_year = datetime.now(timezone.utc).year
    if not 1900 <= year <= current_year + 1:
        raise ValueError(f"{field} must be between 1900 and {current_year + 1}: {year}")
    return year


def _missing_pct(rows: list[dict[str, Any]], field: str) -> float | None:
    """Percentage of rows with a null or blank value; None for empty input."""
    if not rows:
        return None
    missing = sum(
        row.get(field) is None or (isinstance(row.get(field), str) and not row[field].strip())
        for row in rows
    )
    return missing / len(rows) * 100.0


def _atomic_write(table: pa.Table, output: Path) -> None:
    """Write Parquet atomically, refusing to overwrite existing data."""
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(f"Gold output exists; refusing overwrite: {output}")
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=f".{output.stem}.", suffix=".tmp.parquet", dir=output.parent, delete=False
        ) as handle:
            temporary = Path(handle.name)
        pq.write_table(table, temporary, compression="snappy")
        os.link(temporary, output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _table(
    rows: list[dict[str, Any]], fields: list[pa.Field], metadata: dict[bytes, bytes]
) -> pa.Table:
    return pa.Table.from_pylist(rows, schema=pa.schema(fields, metadata=metadata))


CLINICAL_FIELDS = [
    pa.field("country_name", pa.string(), nullable=False),
    pa.field("country_code", pa.string()),
    pa.field("year", pa.int64(), nullable=False),
    pa.field("pathogen", pa.string(), nullable=False),
    pa.field("antimicrobial", pa.string(), nullable=False),
    pa.field("specimen_group", pa.string()),
    pa.field("resistance_pct", pa.float64()),
    pa.field("resistant_count", pa.int64()),
    pa.field("tested_count", pa.int64()),
    pa.field("ci_low", pa.float64()),
    pa.field("ci_high", pa.float64()),
    pa.field("source_release", pa.string(), nullable=False),
]

GENOMIC_FIELDS = [
    pa.field("country_code", pa.string()),
    pa.field("year", pa.int64()),
    pa.field("organism_name", pa.string(), nullable=False),
    pa.field("gene_symbol", pa.string(), nullable=False),
    pa.field("detections", pa.int64(), nullable=False),
    pa.field("eligible_isolates", pa.int64()),
    pa.field("detection_rate", pa.float64()),
    pa.field("ci_low", pa.float64()),
    pa.field("ci_high", pa.float64()),
    pa.field("source_release", pa.string(), nullable=False),
]

COVERAGE_FIELDS = [
    pa.field("source_name", pa.string(), nullable=False),
    pa.field("country_code", pa.string()),
    pa.field("year", pa.int64()),
    pa.field("pathogen", pa.string()),
    pa.field("row_count", pa.int64(), nullable=False),
    pa.field("eligible_records", pa.int64()),
    pa.field("eligibility_pct", pa.float64()),
    pa.field("missing_geo_pct", pa.float64()),
    pa.field("missing_year_pct", pa.float64()),
    pa.field("missing_date_pct", pa.float64()),
    pa.field("coverage_note", pa.string()),
]


def build_gold(
    clinical_csv: str | Path,
    silver_isolates: str | Path,
    silver_findings: str | Path,
    output_dir: str | Path,
    *,
    data_mode: str | None = None,
) -> dict[str, Any]:
    """Build clinical trend, genomic gene summary and source coverage tables.

    Clinical prevalence and Wilson intervals use percentage units (0-100).
    Genomic detection rates and intervals use proportions (0-1). Genomic
    denominators include every eligible assembled isolate in its group,
    including eligible isolates with no AMR-gene finding.
    """
    clinical_path = Path(clinical_csv).expanduser().resolve()
    isolates_path = Path(silver_isolates).expanduser().resolve()
    findings_path = Path(silver_findings).expanduser().resolve()
    destination = Path(output_dir).expanduser().resolve()
    for path in (clinical_path, isolates_path, findings_path):
        if not path.is_file():
            raise FileNotFoundError(f"Gold input not found: {path}")

    clinical_raw = _read_csv(clinical_path)
    isolate_table = pq.read_table(isolates_path)
    finding_table = pq.read_table(findings_path)
    isolate_meta = isolate_table.schema.metadata or {}
    finding_meta = finding_table.schema.metadata or {}
    for key in (b"data_source", b"source_release"):
        if not isolate_meta.get(key) or isolate_meta.get(key) != finding_meta.get(key):
            raise ValueError(f"Silver {key.decode()} metadata mismatch")
    data_source = isolate_meta[b"data_source"].decode().strip()
    release = isolate_meta[b"source_release"].decode().strip()
    if not data_source or not release:
        raise ValueError("Silver data_source and source_release must not be empty")

    # Clinical source: enforce one release and valid count relationships.
    clinical_rows: list[dict[str, Any]] = []
    clinical_releases: set[str] = set()
    for line_number, raw in enumerate(clinical_raw, start=2):
        row = {
            key: value.strip() if value and value.strip() else None for key, value in raw.items()
        }
        try:
            year = _validate_year(_int(row.get("year"), "year"))
            resistant = _int(row.get("resistant_count"), "resistant_count", nullable=True)
            tested = _int(row.get("tested_count"), "tested_count", nullable=True)
            if resistant is not None and resistant < 0:
                raise ValueError("resistant_count must be non-negative")
            if tested is not None and tested <= 0:
                raise ValueError("tested_count must be positive when supplied")
            if resistant is not None and tested is not None and resistant > tested:
                raise ValueError("resistant_count cannot exceed tested_count")
            row_release = row.get("source_release")
            if not row_release:
                raise ValueError("source_release is required")
            clinical_releases.add(row_release)
            if not all(row.get(name) for name in ("country_name", "pathogen", "antimicrobial")):
                raise ValueError("country_name, pathogen and antimicrobial are required")

            if resistant is not None and tested is not None:
                resistance_pct = resistant / tested * 100.0
                ci_low, ci_high = wilson_95_ci(resistant, tested)
                ci_low *= 100.0
                ci_high *= 100.0
            else:
                resistance_pct = ci_low = ci_high = None

            clinical_rows.append(
                {
                    "country_name": row["country_name"],
                    "country_code": row.get("country_code"),
                    "year": year,
                    "pathogen": row["pathogen"],
                    "antimicrobial": row["antimicrobial"],
                    "specimen_group": row.get("specimen_group"),
                    "resistance_pct": resistance_pct,
                    "resistant_count": resistant,
                    "tested_count": tested,
                    "ci_low": ci_low,
                    "ci_high": ci_high,
                    "source_release": row_release,
                }
            )
        except ValueError as exc:
            raise ValueError(f"Clinical CSV row {line_number}: {exc}") from exc

    if not clinical_rows or len(clinical_releases) != 1:
        raise ValueError("Clinical input must contain records from exactly one source_release")
    clinical_release = next(iter(clinical_releases))

    # Genomic denominator: all eligible assembled isolates, including zero-hit.
    isolates = isolate_table.to_pylist()
    eligible = [
        row for row in isolates if row.get("assembly_eligible") is True and row.get("asm_acc")
    ]
    denominator: dict[tuple[Any, Any, Any], set[str]] = defaultdict(set)
    isolate_groups: dict[str, tuple[Any, Any, Any]] = {}
    for row in eligible:
        isolate_id = row.get("isolate_id")
        if not isolate_id:
            raise ValueError("Assembly-eligible isolate is missing isolate_id")
        group = (row.get("country_code"), row.get("collection_year"), row.get("organism_name"))
        denominator[group].add(isolate_id)
        isolate_groups[isolate_id] = group

    hits: dict[tuple[Any, Any, Any, str], set[str]] = defaultdict(set)
    for finding in finding_table.to_pylist():
        if finding.get("is_amr_gene_finding") is not True or not finding.get("gene_symbol"):
            continue
        isolate_id = finding.get("isolate_id")
        group = isolate_groups.get(isolate_id)
        if group is not None:
            hits[(*group, finding["gene_symbol"])].add(isolate_id)

    genomic_rows: list[dict[str, Any]] = []
    for key, isolate_ids in sorted(hits.items(), key=lambda item: tuple(str(v) for v in item[0])):
        country, year, organism, gene = key
        trials = len(denominator[(country, year, organism)])
        successes = len(isolate_ids)
        if successes > trials:
            raise ValueError(f"Genomic detections exceed eligible denominator for {key!r}")
        rate = successes / trials if trials else None
        ci_low, ci_high = wilson_95_ci(successes, trials) if trials else (None, None)
        genomic_rows.append(
            {
                "country_code": country,
                "year": year,
                "organism_name": organism,
                "gene_symbol": gene,
                "detections": successes,
                "eligible_isolates": trials,
                "detection_rate": rate,
                "ci_low": ci_low,
                "ci_high": ci_high,
                "source_release": release,
            }
        )

    # Coverage reports all ingested isolates separately from eligibility.
    total_isolates = len(isolates)
    eligible_count = len(eligible)
    eligibility_pct = eligible_count / total_isolates * 100.0 if total_isolates else None
    coverage_rows = [
        {
            "source_name": "WHO_GLASS_CLINICAL",
            "country_code": None,
            "year": None,
            "pathogen": None,
            "row_count": len(clinical_rows),
            "eligible_records": None,
            "eligibility_pct": None,
            "missing_geo_pct": _missing_pct(clinical_rows, "country_code"),
            "missing_year_pct": _missing_pct(clinical_rows, "year"),
            "missing_date_pct": None,
            "coverage_note": (
                f"source_release={clinical_release}; data_source=WHO_GLASS; "
                "coverage_grain=source; exact collection dates are not supplied"
            ),
        },
        {
            "source_name": "NCBI_ISOLATES",
            "country_code": None,
            "year": None,
            "pathogen": None,
            "row_count": total_isolates,
            "eligible_records": eligible_count,
            "eligibility_pct": eligibility_pct,
            "missing_geo_pct": _missing_pct(isolates, "country_code"),
            "missing_year_pct": _missing_pct(isolates, "collection_year"),
            "missing_date_pct": _missing_pct(isolates, "collection_date"),
            "coverage_note": (
                f"source_release={release}; data_source={data_source}; "
                "coverage_grain=source; eligible means assembly_eligible=true "
                "and non-null asm_acc; all ingested isolates are counted"
            ),
        },
    ]

    # Determine whether this Gold build contains synthetic/mock inputs.
    # Pipeline-provided data_mode takes precedence; direct callers retain
    # conservative detection from source metadata and clinical CSV markers.
    def is_synthetic_marker(value: Any) -> bool:
        marker = str(value or "").strip().lower().replace("-", "_")
        return (
            marker in {"synthetic", "mock", "fixture", "test_fixture"}
            or "synthetic" in marker
            or marker.startswith("mock_")
        )

    metadata_statuses = [
        isolate_meta.get(b"data_status", b"").decode(errors="replace"),
        finding_meta.get(b"data_status", b"").decode(errors="replace"),
        isolate_meta.get(b"source_release", b"").decode(errors="replace"),
        finding_meta.get(b"source_release", b"").decode(errors="replace"),
        isolate_meta.get(b"data_source", b"").decode(errors="replace"),
    ]
    clinical_markers = [
        value
        for row in clinical_raw
        for key, value in row.items()
        if key in {"data_source", "source_release", "reporting_status"}
    ]

    detected_synthetic = any(
        is_synthetic_marker(value) for value in metadata_statuses + clinical_markers
    )

    if data_mode is not None and data_mode not in {"real", "synthetic"}:
        raise ValueError("data_mode must be either 'real' or 'synthetic'")

    synthetic = data_mode == "synthetic" if data_mode is not None else detected_synthetic

    # A real-mode declaration must never override detected synthetic markers.
    if data_mode == "real" and detected_synthetic:
        raise ValueError("Synthetic/mock provenance detected despite data_mode='real'")

    data_status = "synthetic" if synthetic else "source"
    built_at = (
        datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z").encode()
    )

    # Each Gold mart receives metadata for its own source.
    clinical_metadata = {
        b"data_source": b"WHO_GLASS",
        b"source_release": clinical_release.encode(),
        b"gold_format_version": b"1.1",
        b"data_status": data_status.encode(),
        b"built_at_utc": built_at,
    }

    genomic_metadata = {
        b"data_source": data_source.encode(),
        b"source_release": release.encode(),
        b"gold_format_version": b"1.1",
        b"data_status": data_status.encode(),
        b"built_at_utc": built_at,
    }

    coverage_metadata = {
        b"data_source": b"MULTI_SOURCE",
        b"source_release": b"MULTI_SOURCE",
        b"gold_format_version": b"1.1",
        b"data_status": data_status.encode(),
        b"built_at_utc": built_at,
    }

    outputs = {
        destination / "clinical_trend.parquet": _table(
            clinical_rows, CLINICAL_FIELDS, clinical_metadata
        ),
        destination / "genomic_gene_summary.parquet": _table(
            genomic_rows, GENOMIC_FIELDS, genomic_metadata
        ),
        destination / "data_coverage.parquet": _table(
            coverage_rows, COVERAGE_FIELDS, coverage_metadata
        ),
    }
    existing = [str(path) for path in outputs if path.exists()]
    if existing:
        raise FileExistsError(
            "Gold outputs already exist; refusing overwrite: " + ", ".join(existing)
        )

    written: list[Path] = []
    try:
        for path, table in outputs.items():
            _atomic_write(table, path)
            written.append(path)
    except Exception:
        for path in written:
            path.unlink(missing_ok=True)
        raise

    return {
        "clinical_rows": len(clinical_rows),
        "eligible_isolates": eligible_count,
        "genomic_gene_rows": len(genomic_rows),
        "coverage_rows": len(coverage_rows),
        "data_status": "synthetic" if synthetic else "source",
        "output_dir": str(destination),
    }
