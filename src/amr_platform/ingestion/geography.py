"""Controlled ISO-2 / name / ECDC exception -> ISO-3 country normalization with quarantine."""

from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

from amr_platform.config import PROJECT_ROOT

DEFAULT_MAPPING_PATH = PROJECT_ROOT / "config" / "country_iso_mapping.csv"
AGGREGATE_EXCLUSIONS = frozenset({"EU", "EU/EEA", "EU_EEA", "EEA", "GLOBAL", "WORLD"})


@lru_cache(maxsize=4)
def _load_lookup(
    mapping_path: str = str(DEFAULT_MAPPING_PATH),
) -> tuple[dict[str, str], dict[str, str], dict[str, str], str]:
    by_iso3: dict[str, str] = {}
    by_iso2: dict[str, str] = {}
    by_name: dict[str, str] = {}
    version = "iso-map-v1"
    path = Path(mapping_path)
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            iso3 = (row.get("iso3") or "").strip().upper()
            iso2 = (row.get("iso2") or "").strip().upper()
            name = (row.get("country_name") or "").strip().casefold()
            version = (row.get("mapping_version") or version).strip()
            if not iso3:
                continue
            by_iso3[iso3] = iso3
            if iso2:
                by_iso2[iso2] = iso3
            if name:
                by_name[name] = iso3
            for alias in (row.get("aliases") or "").split("|"):
                cleaned = alias.strip()
                if not cleaned:
                    continue
                if len(cleaned) == 2 and cleaned.isalpha():
                    by_iso2[cleaned.upper()] = iso3
                else:
                    by_name[cleaned.casefold()] = iso3
    return by_iso3, by_iso2, by_name, version


def resolve_country_iso3(
    country_code: str | None = None,
    country_name: str | None = None,
    *,
    mapping_path: Path = DEFAULT_MAPPING_PATH,
) -> tuple[str | None, str, str]:
    """Resolve raw country code/name to canonical ISO-3, or mark QUARANTINE_UNMAPPED_GEO.

    Returns ``(iso3_or_none, mapping_status, mapping_version)``.
    Regional aggregates (e.g., ``EU/EEA``) and unknown codes are never silently forced.
    """
    by_iso3, by_iso2, by_name, version = _load_lookup(str(mapping_path.resolve()))
    raw_code = (country_code or "").strip().upper()
    raw_name = (country_name or "").strip()

    if raw_code in AGGREGATE_EXCLUSIONS or raw_name.upper() in AGGREGATE_EXCLUSIONS:
        return None, "QUARANTINE_REGIONAL_AGGREGATE", version

    if raw_code:
        if raw_code in by_iso3:
            return by_iso3[raw_code], "MAPPED_ISO3", version
        if raw_code in by_iso2:
            return by_iso2[raw_code], "MAPPED_ISO2", version

    if raw_name:
        key = raw_name.casefold()
        if key in by_name:
            return by_name[key], "MAPPED_NAME", version

    return None, "QUARANTINE_UNMAPPED_GEO", version
