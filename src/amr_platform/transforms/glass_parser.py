"""Zero-dependency parsers for official WHO GLASS-AMU Excel and GLASS-AMR portal CSVs.

Preserves strict separation between:
  - Antimicrobial Use / Consumption (AMU/AMC): DDDs, population denominators, ATC4 & AWaRe.
  - Clinical AMR Surveillance: InterpretableAST tested & Resistant counts (CTA >=10 BCIs).
"""

from __future__ import annotations

import csv
import re
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from amr_platform.transforms.ncbi_medallion import sha256_file

_CELL_COL_RE = re.compile(r"^([A-Z]+)")
_NS = {
    "s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}


def _col_index(cell_ref: str) -> int:
    match = _CELL_COL_RE.match(cell_ref)
    if not match:
        return 0
    idx = 0
    for ch in match.group(1):
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def _read_xlsx_sheet(zf: zipfile.ZipFile, target_path: str, sst: list[str]) -> list[list[str]]:
    """Parse one XLSX worksheet using stdlib XML (handles sharedStrings & inline strings)."""
    root = ET.fromstring(zf.read(target_path))
    parsed_rows: list[list[str]] = []
    for row_el in root.findall(".//s:sheetData/s:row", _NS):
        cells = row_el.findall("s:c", _NS)
        if not cells:
            continue
        row_map: dict[int, str] = {}
        max_col = 0
        for c in cells:
            ref = c.attrib.get("r", "")
            cidx = _col_index(ref) if ref else max_col
            max_col = max(max_col, cidx)
            ctype = c.attrib.get("t", "")
            v_el = c.find("s:v", _NS)
            if v_el is not None and v_el.text is not None:
                if ctype == "s":
                    row_map[cidx] = sst[int(v_el.text)]
                else:
                    row_map[cidx] = v_el.text
            else:
                is_el = c.find("s:is", _NS)
                if is_el is not None:
                    row_map[cidx] = "".join(t.text or "" for t in is_el.findall(".//s:t", _NS))
        parsed_rows.append([row_map.get(i, "") for i in range(max_col + 1)])
    return parsed_rows


def _norm_col(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")


def _to_float(value: str | None) -> float | None:
    if value is None:
        return None
    s = value.strip()
    if not s or s.lower() in {"na", "n/a", "null", "none", "."}:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _to_int(value: str | None) -> int | None:
    f = _to_float(value)
    if f is None:
        return None
    return int(round(f))


def _write_rows_parquet(rows: list[dict[str, Any]], dest: Path, metadata: dict[str, str]) -> int:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp.parquet")
    table = pa.Table.from_pylist(rows) if rows else pa.table({})
    meta_bytes = {k.encode("utf-8"): str(v).encode("utf-8") for k, v in metadata.items()}
    table = table.replace_schema_metadata({**(table.schema.metadata or {}), **meta_bytes})
    pq.write_table(table, tmp, compression="zstd")
    tmp.replace(dest)
    return table.num_rows


def parse_glass_amu_xlsx(
    xlsx_path: Path,
    silver_dir: Path,
    gold_dir: Path,
    *,
    source_release: str = "GLASS-AMU-2016-24-2026-11-30",
) -> dict[str, Any]:
    """Extract Contextual Info, ATC4, and AWaRe sheets from WHO GLASS-AMU Excel into Parquet."""
    if not xlsx_path.is_file():
        raise FileNotFoundError(xlsx_path)

    sha = sha256_file(xlsx_path)
    built_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    meta = {
        "data_source": "WHO_GLASS_AMU",
        "source_release": source_release,
        "source_sha256": sha,
        "data_status": "source",
        "gold_format_version": "1.2",
        "built_at_utc": built_at,
        "transform_engine": "stdlib_xml+pyarrow",
    }

    target_sheets = {
        "Data contextual info": "glass_amu_context",
        "Antimicrobial_Use_ATC4": "glass_amu_atc4",
        "Antibiotic_Use_AWaRe": "glass_amu_aware",
    }
    counts: dict[str, int] = {}
    with zipfile.ZipFile(xlsx_path) as zf:
        sst: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.findall("s:si", _NS):
                sst.append("".join(t.text or "" for t in si.findall(".//s:t", _NS)))

        rels = {
            el.attrib["Id"]: el.attrib["Target"]
            for el in ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        }
        wb = ET.fromstring(zf.read("xl/workbook.xml"))
        for sh in wb.findall(".//s:sheet", _NS):
            name = sh.attrib["name"]
            if name not in target_sheets:
                continue
            rid = sh.attrib[
                "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
            ]
            target = "xl/" + rels[rid].lstrip("/")
            if target.startswith("xl/xl/"):
                target = target[3:]
            raw_rows = _read_xlsx_sheet(zf, target, sst)
            if not raw_rows:
                continue
            headers = [_norm_col(h) for h in raw_rows[0]]
            records: list[dict[str, Any]] = []
            for vals in raw_rows[1:]:
                if not any(v.strip() for v in vals):
                    continue
                padded = vals + [""] * max(0, len(headers) - len(vals))
                row = {
                    headers[i]: (padded[i].strip() or None)
                    for i in range(len(headers))
                    if headers[i]
                }
                # Coerce known numeric columns cleanly without turning missing into 0
                for num_col in ("year", "population_wpp"):
                    if num_col in row:
                        row[num_col] = _to_int(row[num_col])
                for flt_col in (
                    "population_coverage",
                    "ddd",
                    "did",
                    "ddd_per_1000_inhabitants_per_day",
                    "relative_use",
                    "percentage",
                ):
                    if flt_col in row:
                        row[flt_col] = _to_float(row[flt_col])
                row["data_source"] = "WHO_GLASS_AMU"
                row["source_release"] = source_release
                records.append(row)

            slug = target_sheets[name]
            silver_out = silver_dir / f"{slug}.parquet"
            counts[slug] = _write_rows_parquet(records, silver_out, meta)
            # Copy directly to Gold with identical strict consumption grain
            _write_rows_parquet(records, gold_dir / f"gold_{slug}.parquet", meta)

    return {"source_sha256": sha, "tables": counts, "source_release": source_release}


def parse_glass_amr_portal_csvs(
    csv_2024: Path,
    csv_ts: Path,
    silver_dir: Path,
    gold_dir: Path,
    *,
    source_release: str = "GLASS-AMR-2026-11-30-portal-samples",
) -> dict[str, Any]:
    """Extract InterpretableAST & Resistant counts from WHO GLASS Shiny portal CSV exports."""
    built_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    meta = {
        "data_source": "WHO_GLASS_AMR_PORTAL_SAMPLE",
        "source_release": source_release,
        "data_status": "source",
        "gold_format_version": "1.2",
        "built_at_utc": built_at,
        "transform_engine": "stdlib_csv+pyarrow",
    }

    records: list[dict[str, Any]] = []
    arithmetic_mismatches = 0

    # 1. 2024 Bloodstream boxplot rows (header right after "Data for boxplots")
    if csv_2024.is_file():
        lines = csv_2024.read_text(encoding="utf-8-sig").splitlines()
        start = next(
            (i + 1 for i, ln in enumerate(lines) if ln.strip() == "Data for boxplots"), None
        )
        if start is not None:
            reader = csv.DictReader(lines[start:])
            for r in reader:
                if not r.get("Iso3"):
                    continue
                tested = _to_int(r.get("InterpretableAST"))
                resistant = _to_int(r.get("Resistant"))
                pct = _to_float(r.get("ResistancePercentage"))
                if tested and resistant is not None and pct is not None and tested > 0:
                    if abs(pct - (resistant * 100.0 / tested)) > 1.0:
                        arithmetic_mismatches += 1
                records.append(
                    {
                        "export_section": "2024_bloodstream_cross_section",
                        "country_iso3": r.get("Iso3", "").strip().upper(),
                        "country_name": r.get("CountryTerritoryArea", "").strip(),
                        "who_region": r.get("WHORegionName", "").strip(),
                        "year": 2024,
                        "specimen_group": r.get("Specimen", "").strip(),
                        "pathogen": r.get("PathogenName", "").strip(),
                        "antimicrobial": r.get("AntibioticName", "").strip(),
                        "total_specimen_isolates": None,
                        "tested_count": tested,
                        "resistant_count": resistant,
                        "reported_resistance_pct": pct,
                        "data_source": "WHO_GLASS_AMR_PORTAL_SAMPLE",
                        "source_release": source_release,
                    }
                )

    # 2. 2018-2024 Bloodstream time-series rows (header right after "Data for line plots for individual CTAs")
    if csv_ts.is_file():
        lines = csv_ts.read_text(encoding="utf-8-sig").splitlines()
        start = next(
            (
                i + 1
                for i, ln in enumerate(lines)
                if "Data for line plots for individual CTAs" in ln
            ),
            None,
        )
        if start is not None:
            reader = csv.DictReader(lines[start:])
            for r in reader:
                if not r.get("Iso3"):
                    continue
                tested = _to_int(r.get("InterpretableAST"))
                resistant = _to_int(r.get("Resistant"))
                pct = _to_float(r.get("PercentResistant"))
                if tested and resistant is not None and pct is not None and tested > 0:
                    if abs(pct - (resistant * 100.0 / tested)) > 1.0:
                        arithmetic_mismatches += 1
                records.append(
                    {
                        "export_section": "2018_2024_bloodstream_timeseries",
                        "country_iso3": r.get("Iso3", "").strip().upper(),
                        "country_name": r.get("CountryTerritoryArea", "").strip(),
                        "who_region": r.get("WHORegionName", "").strip(),
                        "year": _to_int(r.get("Year")),
                        "specimen_group": r.get("Specimen", "").strip(),
                        "pathogen": r.get("PathogenName", "").strip(),
                        "antimicrobial": r.get("AbTargets", "").strip(),
                        "total_specimen_isolates": _to_int(r.get("TotalSpecimenIsolates")),
                        "tested_count": tested,
                        "resistant_count": resistant,
                        "reported_resistance_pct": pct,
                        "data_source": "WHO_GLASS_AMR_PORTAL_SAMPLE",
                        "source_release": source_release,
                    }
                )

    slv_n = _write_rows_parquet(records, silver_dir / "glass_amr_portal_sample.parquet", meta)
    gld_n = _write_rows_parquet(records, gold_dir / "gold_glass_amr_sample.parquet", meta)
    return {
        "silver_rows": slv_n,
        "gold_rows": gld_n,
        "arithmetic_mismatches_gt_1pp": arithmetic_mismatches,
        "source_release": source_release,
    }


def _parse_single_glass_amr_csv(
    path: Path, source_release: str
) -> tuple[list[dict[str, Any]], int]:
    """Parse one WHO GLASS-AMR Shiny portal CSV (either boxplot cross-section or TS line plot)."""
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    records: list[dict[str, Any]] = []
    mismatches = 0

    box_start = next(
        (i + 1 for i, ln in enumerate(lines) if ln.strip() == "Data for boxplots"), None
    )
    if box_start is not None:
        yr_match = re.search(r"(20\d{2})", path.name)
        default_year = int(yr_match.group(1)) if yr_match else 2024
        reader = csv.DictReader(lines[box_start:])
        for r in reader:
            if not r.get("Iso3"):
                continue
            tested = _to_int(r.get("InterpretableAST"))
            resistant = _to_int(r.get("Resistant"))
            pct = _to_float(r.get("ResistancePercentage") or r.get("PercentResistant"))
            if tested and resistant is not None and pct is not None and tested > 0:
                if abs(pct - (resistant * 100.0 / tested)) > 1.0:
                    mismatches += 1
            records.append(
                {
                    "export_section": f"{default_year}_bloodstream_cross_section",
                    "country_iso3": r.get("Iso3", "").strip().upper(),
                    "country_name": r.get("CountryTerritoryArea", "").strip(),
                    "who_region": r.get("WHORegionName", "").strip(),
                    "year": _to_int(r.get("Year")) or default_year,
                    "specimen_group": r.get("Specimen", "").strip(),
                    "pathogen": r.get("PathogenName", "").strip(),
                    "antimicrobial": (r.get("AntibioticName") or r.get("AbTargets") or "").strip(),
                    "total_specimen_isolates": _to_int(r.get("TotalSpecimenIsolates")),
                    "tested_count": tested,
                    "resistant_count": resistant,
                    "reported_resistance_pct": pct,
                    "source_file": path.name,
                    "data_source": "WHO_GLASS_AMR_PORTAL_SAMPLE",
                    "source_release": source_release,
                }
            )
        return records, mismatches

    ts_start = next(
        (i + 1 for i, ln in enumerate(lines) if "Data for line plots for individual CTAs" in ln),
        None,
    )
    if ts_start is not None:
        reader = csv.DictReader(lines[ts_start:])
        for r in reader:
            if not r.get("Iso3"):
                continue
            tested = _to_int(r.get("InterpretableAST"))
            resistant = _to_int(r.get("Resistant"))
            pct = _to_float(r.get("PercentResistant") or r.get("ResistancePercentage"))
            if tested and resistant is not None and pct is not None and tested > 0:
                if abs(pct - (resistant * 100.0 / tested)) > 1.0:
                    mismatches += 1
            records.append(
                {
                    "export_section": "2018_2024_bloodstream_timeseries",
                    "country_iso3": r.get("Iso3", "").strip().upper(),
                    "country_name": r.get("CountryTerritoryArea", "").strip(),
                    "who_region": r.get("WHORegionName", "").strip(),
                    "year": _to_int(r.get("Year")),
                    "specimen_group": r.get("Specimen", "").strip(),
                    "pathogen": r.get("PathogenName", "").strip(),
                    "antimicrobial": (r.get("AbTargets") or r.get("AntibioticName") or "").strip(),
                    "total_specimen_isolates": _to_int(r.get("TotalSpecimenIsolates")),
                    "tested_count": tested,
                    "resistant_count": resistant,
                    "reported_resistance_pct": pct,
                    "source_file": path.name,
                    "data_source": "WHO_GLASS_AMR_PORTAL_SAMPLE",
                    "source_release": source_release,
                }
            )
    return records, mismatches


def parse_all_glass_amr_portal_csvs(
    glass_dir: Path,
    silver_dir: Path,
    gold_dir: Path,
    *,
    source_release: str = "GLASS-AMR-2026-11-30-portal-expanded",
) -> dict[str, Any]:
    """Ingest all downloaded WHO GLASS-AMR Shiny portal CSVs into Silver & Gold Parquet."""
    built_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    meta = {
        "data_source": "WHO_GLASS_AMR_PORTAL_SAMPLE",
        "source_release": source_release,
        "data_status": "source",
        "gold_format_version": "1.2",
        "built_at_utc": built_at,
        "transform_engine": "stdlib_csv+pyarrow",
    }
    csv_files = sorted(glass_dir.glob("who_glass_amr_*.csv"))
    all_records: list[dict[str, Any]] = []
    seen_keys: set[tuple[Any, ...]] = set()
    file_counts: dict[str, int] = {}
    total_mismatches = 0
    dedup_skipped = 0

    for fp in csv_files:
        recs, mm = _parse_single_glass_amr_csv(fp, source_release)
        total_mismatches += mm
        file_counts[fp.name] = len(recs)
        for rec in recs:
            key = (
                rec["export_section"],
                rec["country_iso3"],
                rec["year"],
                rec["specimen_group"],
                rec["pathogen"],
                rec["antimicrobial"],
            )
            if key in seen_keys:
                dedup_skipped += 1
                continue
            seen_keys.add(key)
            all_records.append(rec)

    slv_n = _write_rows_parquet(all_records, silver_dir / "glass_amr_portal_sample.parquet", meta)
    gld_n = _write_rows_parquet(all_records, gold_dir / "gold_glass_amr_sample.parquet", meta)
    return {
        "files_parsed": len(csv_files),
        "file_row_counts": file_counts,
        "dedup_skipped": dedup_skipped,
        "silver_rows": slv_n,
        "gold_rows": gld_n,
        "arithmetic_mismatches_gt_1pp": total_mismatches,
        "source_release": source_release,
    }
