"""Normalize user-downloaded ECDC Surveillance Atlas (EARS-Net) CSV exports.

Supports both ECDC Atlas long-format exports (where Indicator separates
percentage resistant from total tested isolates) and flat tabular CSV exports.
Enforces strict integer validation, controlled ISO-2/name -> ISO-3 country mapping
with unmapped quarantine metadata, and NULL vs. 0 preservation.
"""
from __future__ import annotations

import csv
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from amr_platform.ingestion.geography import resolve_country_iso3

FLAT_ALIASES = {
    "country_name": ("country_name", "regionname", "country", "reportingcountry"),
    "country_code": ("country_code", "regioncode", "country_iso3", "iso3"),
    "year": ("year", "time", "reporting_year"),
    "pathogen": ("pathogen", "organism", "bacteria", "population"),
    "antimicrobial": ("antimicrobial", "antibiotic", "antimicrobial_group"),
    "specimen_group": ("specimen_group", "specimen", "sample_type"),
    "resistant_count": ("resistant_count", "number_resistant", "resistant"),
    "tested_count": ("tested_count", "total_tested", "number_tested", "tested"),
    "reported_resistance_pct": (
        "reported_resistance_pct",
        "resistance_pct",
        "percent_resistant",
        "pct_resistant",
    ),
    "breakpoint_standard": ("breakpoint_standard", "guideline", "standard"),
}

LONG_PCT_KEYWORDS = ("percentage", "percent", "%", "proportion")
LONG_TESTED_KEYWORDS = ("total tested", "tested isolates", "number of tested", "denominator")
LONG_RESISTANT_KEYWORDS = ("resistant isolates, number", "number of resistant", "resistant count")
MISSING_TOKENS = {"", "-", "na", "n/a", "null", "none", "not reported", "not available"}
_STRICT_INT_RE = re.compile(r"^[+-]?\d+$")


def _lookup(raw: dict[str, str]) -> dict[str, str]:
    return {key.strip().casefold(): (value or "").strip() for key, value in raw.items() if key}


def _clean_val(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    if stripped.casefold() in MISSING_TOKENS:
        return None
    return stripped


def _pick(source: dict[str, str], aliases: tuple[str, ...]) -> str | None:
    for alias in aliases:
        val = _clean_val(source.get(alias.casefold()))
        if val is not None:
            return val
    return None


def _parse_int(value: str | None, field: str, *, nullable: bool = True) -> int | None:
    """Parse an exact integer count; reject decimals instead of silently truncating."""
    cleaned = _clean_val(value)
    if cleaned is None:
        if nullable:
            return None
        raise ValueError(f"{field} is missing")
    compact = cleaned.replace(",", "").strip()
    if not _STRICT_INT_RE.match(compact):
        raise ValueError(f"{field} must be a strict integer without decimals, got {cleaned!r}")
    num = int(compact)
    if num < 0:
        raise ValueError(f"{field} cannot be negative")
    return num


def _parse_pct(value: str | None, field: str) -> float | None:
    cleaned = _clean_val(value)
    if cleaned is None:
        return None
    try:
        pct = float(cleaned.replace("%", "").replace(",", ".").strip())
    except ValueError as exc:
        raise ValueError(f"{field} must be numeric, got {cleaned!r}") from exc
    if not 0.0 <= pct <= 100.0:
        raise ValueError(f"{field} outside 0..100: {pct}")
    return pct


def _split_population(population: str) -> tuple[str | None, str | None]:
    """Split ECDC Atlas Population values like 'Escherichia coli|Carbapenems' if combined."""
    for sep in ("|", " - ", " / "):
        if sep in population:
            left, right = population.split(sep, 1)
            return left.strip() or None, right.strip() or None
    return population.strip() or None, None


def _is_ecdc_atlas_long(fieldnames: list[str]) -> bool:
    cols = {name.strip().casefold() for name in fieldnames if name}
    return {"indicator", "numvalue"}.issubset(cols) and bool({"regionname", "regioncode"} & cols)


def _normalize_long_rows(
    reader: csv.DictReader[str],
    *,
    source_release: str,
    strict_integrity: bool,
    pct_tolerance: float,
    default_specimen_group: str | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    grouped: dict[tuple[str, str, int, str, str], dict[str, Any]] = {}
    warnings: list[str] = []
    now_iso = datetime.now(timezone.utc).isoformat()
    max_year = datetime.now(timezone.utc).year + 1

    for line, raw in enumerate(reader, start=2):
        src = _lookup(raw)
        if not any(src.values()):
            continue
        country_name = _pick(src, ("regionname", "country_name", "country"))
        raw_code = _pick(src, ("regioncode", "country_code", "iso3"))
        year = _parse_int(_pick(src, ("time", "year")), "year", nullable=False)
        if year is None or not 1995 <= year <= max_year:
            raise ValueError(f"EARS-Net row {line}: year outside accepted range")
        pathogen = _pick(src, ("pathogen", "organism", "bacteria"))
        antimicrobial = _pick(src, ("antimicrobial", "antibiotic", "antimicrobial_group"))
        population = _pick(src, ("population",))
        if population and (not pathogen or not antimicrobial):
            pop_org, pop_ab = _split_population(population)
            pathogen = pathogen or pop_org
            antimicrobial = antimicrobial or pop_ab
        if not country_name or not pathogen or not antimicrobial:
            raise ValueError(
                f"EARS-Net row {line}: missing country_name, pathogen, or antimicrobial"
            )
        iso3, geo_status, geo_version = resolve_country_iso3(raw_code, country_name)
        indicator = (_pick(src, ("indicator",)) or "").casefold()
        raw_num = _pick(src, ("numvalue", "value"))
        key = (country_name, raw_code or "", year, pathogen, antimicrobial)
        record = grouped.setdefault(
            key,
            {
                "country_name": country_name,
                "country_code": iso3,
                "country_code_raw": raw_code,
                "geo_mapping_status": geo_status,
                "geo_mapping_version": geo_version,
                "year": year,
                "pathogen": pathogen,
                "antimicrobial": antimicrobial,
                "specimen_group": _pick(src, ("specimen_group", "specimen"))
                or default_specimen_group,
                "measure_type": "percent_resistant",
                "resistant_count": None,
                "tested_count": None,
                "reported_resistance_pct": None,
                "breakpoint_standard": _pick(src, ("breakpoint_standard", "guideline")),
                "data_source": "ECDC_EARS_NET",
                "source_release": source_release.strip(),
                "ingested_at": now_iso,
            },
        )
        if any(tok in indicator for tok in LONG_PCT_KEYWORDS):
            record["reported_resistance_pct"] = _parse_pct(raw_num, "reported_resistance_pct")
        elif any(tok in indicator for tok in LONG_TESTED_KEYWORDS):
            record["tested_count"] = _parse_int(raw_num, "tested_count")
        elif any(tok in indicator for tok in LONG_RESISTANT_KEYWORDS):
            record["resistant_count"] = _parse_int(raw_num, "resistant_count")

    rows = list(grouped.values())
    for idx, row in enumerate(rows, start=1):
        res = row["resistant_count"]
        tested = row["tested_count"]
        pct = row["reported_resistance_pct"]
        if res is not None and tested is not None:
            if res > tested:
                raise ValueError(
                    f"EARS-Net grouped row {idx}: resistant_count exceeds tested_count"
                )
            if tested > 0 and pct is not None:
                recomputed = (res / tested) * 100.0
                if abs(pct - recomputed) > pct_tolerance:
                    msg = (
                        f"EARS-Net grouped row {idx}: reported {pct:.2f}% differs from "
                        f"recomputed {recomputed:.2f}% ({res}/{tested})"
                    )
                    if strict_integrity:
                        raise ValueError(msg)
                    warnings.append(msg)
    return rows, warnings


def normalize_earsnet_clinical(
    input_path: Path,
    output_path: Path,
    *,
    source_release: str = "unspecified",
    strict_integrity: bool = False,
    pct_tolerance: float = 1.0,
    default_specimen_group: str | None = None,
) -> dict[str, Any]:
    """Normalize ECDC EARS-Net export (long or flat CSV) into canonical clinical grain."""
    source, output = Path(input_path), Path(output_path)
    if not source.is_file():
        raise FileNotFoundError(source)
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite {output}")
    output.parent.mkdir(parents=True, exist_ok=True)

    with source.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("EARS-Net export has no header")
        if _is_ecdc_atlas_long(list(reader.fieldnames)):
            fmt = "ecdc_atlas_long"
            rows, warnings = _normalize_long_rows(
                reader,
                source_release=source_release,
                strict_integrity=strict_integrity,
                pct_tolerance=pct_tolerance,
                default_specimen_group=default_specimen_group,
            )
        else:
            fmt = "flat"
            rows, warnings = [], []
            now_iso = datetime.now(timezone.utc).isoformat()
            max_year = datetime.now(timezone.utc).year + 1
            for line, raw in enumerate(reader, start=2):
                src = _lookup(raw)
                if not any(src.values()):
                    continue
                mapped = {k: _pick(src, aliases) for k, aliases in FLAT_ALIASES.items()}
                missing = [
                    f
                    for f in ("country_name", "year", "pathogen", "antimicrobial")
                    if not mapped.get(f)
                ]
                if missing:
                    raise ValueError(f"EARS-Net row {line}: missing required fields {missing}")
                year = _parse_int(mapped["year"], "year", nullable=False)
                if year is None or not 1995 <= year <= max_year:
                    raise ValueError(f"EARS-Net row {line}: year outside accepted range")
                res = _parse_int(mapped["resistant_count"], "resistant_count")
                tested = _parse_int(mapped["tested_count"], "tested_count")
                pct = _parse_pct(mapped["reported_resistance_pct"], "reported_resistance_pct")
                if res is not None and tested is not None and res > tested:
                    raise ValueError(f"EARS-Net row {line}: resistant_count exceeds tested_count")
                if res is not None and tested is not None and tested > 0 and pct is not None:
                    recomputed = (res / tested) * 100.0
                    if abs(pct - recomputed) > pct_tolerance:
                        msg = (
                            f"EARS-Net row {line}: reported {pct:.2f}% differs from "
                            f"recomputed {recomputed:.2f}% ({res}/{tested})"
                        )
                        if strict_integrity:
                            raise ValueError(msg)
                        warnings.append(msg)
                iso3, geo_status, geo_version = resolve_country_iso3(
                    mapped["country_code"], mapped["country_name"]
                )
                rows.append(
                    {
                        "country_name": mapped["country_name"],
                        "country_code": iso3,
                        "country_code_raw": mapped["country_code"],
                        "geo_mapping_status": geo_status,
                        "geo_mapping_version": geo_version,
                        "year": year,
                        "pathogen": mapped["pathogen"],
                        "antimicrobial": mapped["antimicrobial"],
                        "specimen_group": mapped["specimen_group"]
                        or default_specimen_group,
                        "measure_type": "percent_resistant",
                        "resistant_count": res,
                        "tested_count": tested,
                        "reported_resistance_pct": pct,
                        "breakpoint_standard": mapped["breakpoint_standard"],
                        "data_source": "ECDC_EARS_NET",
                        "source_release": source_release.strip(),
                        "ingested_at": now_iso,
                    }
                )

    if not rows:
        raise ValueError("EARS-Net export contains no data rows")
    with output.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    quarantined_geo = sum(
        1 for row in rows if str(row.get("geo_mapping_status", "")).startswith("QUARANTINE")
    )
    return {
        "rows": len(rows),
        "format": fmt,
        "output": str(output),
        "source_release": source_release,
        "integrity_warnings": warnings,
        "quarantined_geo_rows": quarantined_geo,
    }
