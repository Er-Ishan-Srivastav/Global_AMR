"""Normalize a user-downloaded WHO GLASS export to the canonical clinical grain.

This adapter intentionally accepts local exports rather than scraping undocumented endpoints.
Column aliases are explicit and can be extended when a specific GLASS release is reviewed.
"""
from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ALIASES = {
    "country_name": ("country_name", "country", "country/area"),
    "country_code": ("country_code", "country_iso3", "iso3", "country_territory_code"),
    "year": ("year", "reporting_year", "year_of_data"),
    "pathogen": ("pathogen", "organism", "bacterial_species"),
    "antimicrobial": ("antimicrobial", "antibiotic", "antimicrobial_agent"),
    "specimen_group": ("specimen_group", "specimen", "specimen_type"),
    "resistant_count": ("resistant_count", "number_resistant", "resistant"),
    "tested_count": ("tested_count", "number_tested", "tested"),
    "reported_resistance_pct": ("reported_resistance_pct", "resistance_pct", "percent_resistant"),
    "reporting_status": ("reporting_status", "status"),
}
REQUIRED = ("country_name", "year", "pathogen", "antimicrobial")


def _pick(row: dict[str, str], aliases: tuple[str, ...]) -> str | None:
    lookup = {key.strip().casefold(): value for key, value in row.items() if key}
    for alias in aliases:
        value = lookup.get(alias.casefold())
        if value is not None and value.strip():
            return value.strip()
    return None


def _integer(value: str | None, field: str, *, nullable: bool = True) -> int | None:
    if value is None:
        if nullable:
            return None
        raise ValueError(f"{field} is missing")
    try:
        number = int(value)
    except ValueError as exc:
        raise ValueError(f"{field} must be an integer, got {value!r}") from exc
    if number < 0:
        raise ValueError(f"{field} cannot be negative")
    return number


def normalize_glass_clinical(
    input_path: Path, output_path: Path, *, source_release: str = "unspecified"
) -> dict[str, Any]:
    """Write canonical WHO GLASS clinical CSV; never infer missing counts as zero."""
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
            raise ValueError("GLASS export has no header")
        for line, raw in enumerate(reader, start=2):
            row = {key: _pick(raw, aliases) for key, aliases in ALIASES.items()}
            missing = [field for field in REQUIRED if not row.get(field)]
            if missing:
                raise ValueError(f"GLASS row {line}: missing required fields {missing}")
            year = _integer(row["year"], "year", nullable=False)
            if year is None or not 1900 <= year <= datetime.now(timezone.utc).year + 1:
                raise ValueError(f"GLASS row {line}: year outside accepted range")
            resistant = _integer(row["resistant_count"], "resistant_count")
            tested = _integer(row["tested_count"], "tested_count")
            pct = None
            if row["reported_resistance_pct"] is not None:
                try:
                    pct = float(row["reported_resistance_pct"].replace("%", "").strip())
                except ValueError as exc:
                    raise ValueError(f"GLASS row {line}: invalid resistance percentage") from exc
                if not 0 <= pct <= 100:
                    raise ValueError(f"GLASS row {line}: resistance percentage outside 0..100")
            if resistant is not None and tested is not None and resistant > tested:
                raise ValueError(f"GLASS row {line}: resistant_count exceeds tested_count")
            rows.append({
                **row, "year": year, "resistant_count": resistant, "tested_count": tested,
                "reported_resistance_pct": pct, "data_source": "WHO_GLASS",
                "source_release": source_release.strip(),
                "ingested_at": datetime.now(timezone.utc).isoformat(),
            })
    if not rows:
        raise ValueError("GLASS export contains no data rows")
    fields = list(rows[0])
    with output.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return {"rows": len(rows), "output": str(output), "source_release": source_release}
