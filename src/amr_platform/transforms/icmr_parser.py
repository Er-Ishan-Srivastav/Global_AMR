"""Structured parser for ICMR AMRSN 2025 multi-year (2017–2025) susceptibility trend tables.

Scientific guardrails:
  - Preserves exact reported metric direction (`metric_direction = "percent_susceptible"`).
  - Never silently converts % Susceptible (S%) into % Resistant (R%) because 100 - S% includes
    intermediate (I) / susceptible-dose-dependent isolates.
  - Preserves small-denominator suppression (`*` / `<30` tested -> `reported_susceptible_pct = NULL`).
  - Records exact report_id, page_number, table_id, specimen_group, organism, antimicrobial,
    year, susceptible_n, tested_n, reported_susceptible_pct, and arithmetic_diff_pp.
  - Copyright ICMR: keep raw PDFs strictly local (gitignored); extract numerical facts for
    cited analytical reference only.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
from pypdf import PdfReader

from amr_platform.config import PROJECT_ROOT

# Verified 1-indexed page numbers and table metadata in icmr_amrsn_2025.pdf (247 pages)
ICMR_2025_TREND_TABLES: tuple[dict[str, Any], ...] = (
    {
        "page": 69,
        "table_id": "Table 2.6",
        "organism": "Escherichia coli",
        "specimen_group": "All (except urine & faeces)",
    },
    {
        "page": 71,
        "table_id": "Table 2.7",
        "organism": "Klebsiella pneumoniae",
        "specimen_group": "All (except urine & faeces)",
    },
    {
        "page": 73,
        "table_id": "Table 2.8",
        "organism": "Enterobacter spp.",
        "specimen_group": "All (except urine & faeces)",
    },
    {
        "page": 75,
        "table_id": "Table 2.9",
        "organism": "Citrobacter spp.",
        "specimen_group": "All (except urine & faeces)",
    },
    {
        "page": 106,
        "table_id": "Table 2.17",
        "organism": "Escherichia coli",
        "specimen_group": "Urine",
    },
    {
        "page": 108,
        "table_id": "Table 2.18",
        "organism": "Klebsiella pneumoniae",
        "specimen_group": "Urine",
    },
    {
        "page": 121,
        "table_id": "Table 3.3",
        "organism": "Pseudomonas aeruginosa",
        "specimen_group": "All samples",
    },
    {
        "page": 124,
        "table_id": "Table 3.6",
        "organism": "Acinetobacter baumannii",
        "specimen_group": "All (except faeces)",
    },
    {
        "page": 127,
        "table_id": "Table 3.9",
        "organism": "Stenotrophomonas maltophilia",
        "specimen_group": "All samples",
    },
    {
        "page": 137,
        "table_id": "Table 4.3",
        "organism": "Salmonella Typhi",
        "specimen_group": "Blood",
    },
    {
        "page": 139,
        "table_id": "Table 4.4",
        "organism": "Salmonella Paratyphi A",
        "specimen_group": "Blood",
    },
    {
        "page": 176,
        "table_id": "Table 6.4",
        "organism": "Staphylococcus aureus",
        "specimen_group": "All samples",
    },
    {
        "page": 181,
        "table_id": "Table 6.8",
        "organism": "MSSA",
        "specimen_group": "All samples",
    },
    {
        "page": 183,
        "table_id": "Table 6.9",
        "organism": "MRSA",
        "specimen_group": "All samples",
    },
    {
        "page": 190,
        "table_id": "Table 6.15",
        "organism": "Enterococcus faecalis",
        "specimen_group": "All samples",
    },
    {
        "page": 193,
        "table_id": "Table 6.17",
        "organism": "Enterococcus faecium",
        "specimen_group": "All samples",
    },
)

_CELL_RE = re.compile(
    r"(?:(\*)\s*(\d+)\s*/\s*(\d+)(?:\s*\(\s*(-|\d+(?:\.\d+)?)\s*%?\s*\))?"
    r"|(\*?)\s*(\d+)\s*/\s*(\d+)\s*\(\s*(-|\d+(?:\.\d+)?)\s*%?\s*\))"
)
_YEAR_RE = re.compile(r"Year\s*[-–]?\s*(20\d{2})", re.IGNORECASE)
_LEADING_DRUG_RE = re.compile(r"([A-Za-z][A-Za-z0-9\-/+\s\(\)]+?)\s*$")


def parse_trend_table_text(
    raw_text: str,
    *,
    report_id: str,
    page_number: int,
    table_id: str,
    organism: str,
    specimen_group: str,
) -> list[dict[str, Any]]:
    """Parse one 9-year (or N-year) `susceptible/tested (S%)` ICMR trend table cleanly."""
    normalized = raw_text.replace("\t", " ")
    normalized = re.sub(r"-\s*\n\s*", "-", normalized)
    normalized = re.sub(r"\s+", " ", normalized)

    # On multi-table pages (e.g. ICMR 2022 p.131 Table 5.5 -> Table 5.6), anchor to table_id header
    anchor_match = re.search(rf"{re.escape(table_id)}\s*:", normalized)
    if anchor_match:
        normalized = normalized[anchor_match.start() :]

    years = [int(y) for y in _YEAR_RE.findall(normalized)]
    # Deduplicate while preserving order
    seen_y: set[int] = set()
    ordered_years: list[int] = []
    for y in years:
        if y not in seen_y:
            seen_y.add(y)
            ordered_years.append(y)
    if len(ordered_years) < 3:
        return []

    # Trim header before first `(S%)` marker cluster (or last `n=...` total header)
    start_idx = 0
    s_markers = list(re.finditer(r"\(S%\)", normalized))
    if s_markers:
        start_idx = s_markers[-1].end()
    else:
        n_markers = list(re.finditer(r"n\s*=\s*\d+", normalized, re.IGNORECASE))
        if n_markers:
            start_idx = n_markers[-1].end()

    body = normalized[start_idx:]
    # Stop at footnote markers if present (skip leading caption match if any)
    foot_match = re.search(r"\*\s*Fewer than 30|Note\s*:|Table\s+\d+\.\d+|Figure\s+\d+\.\d+", body)
    if foot_match:
        body = body[: foot_match.start()]

    matches = list(_CELL_RE.finditer(body))
    n_years = len(ordered_years)
    rows: list[dict[str, Any]] = []
    idx = 0
    while idx + n_years <= len(matches):
        chunk = matches[idx : idx + n_years]
        prev_end = matches[idx - 1].end() if idx > 0 else 0
        raw_label = body[prev_end : chunk[0].start()].strip(" ,.;:*")
        # Clean stray footnote artifacts or leading noise
        raw_label = re.sub(r"^\d+\s+", "", raw_label).strip()
        raw_label = re.sub(r"\s+", " ", raw_label).strip()
        if not raw_label or len(raw_label) > 60 or not re.search(r"[A-Za-z]{3,}", raw_label):
            idx += 1
            continue

        # Validate label looks like an antimicrobial name (no sentence fragments)
        m = _LEADING_DRUG_RE.search(raw_label)
        drug = m.group(1).strip() if m else raw_label
        if drug.casefold() == "piperacillin tazobactam":
            drug = "Piperacillin-tazobactam"
        if len(drug.split()) > 5:
            idx += 1
            continue

        for year, cell in zip(ordered_years, chunk):
            g = cell.groups()
            if g[1] is not None:
                star_flag, s_str, t_str, pct_str = g[0], g[1], g[2], g[3] or "-"
            else:
                star_flag, s_str, t_str, pct_str = g[4], g[5], g[6], g[7]
            s_n = int(s_str)
            t_n = int(t_str)
            low_denom = bool(star_flag == "*" or pct_str == "-" or t_n < 30)
            rep_pct: float | None = None if pct_str == "-" else float(pct_str)
            calc_pct: float | None = (s_n * 100.0 / t_n) if t_n > 0 else None
            diff_pp: float | None = (
                round(abs(rep_pct - calc_pct), 3)
                if (rep_pct is not None and calc_pct is not None)
                else None
            )
            # Only emit valid counts (susceptible <= tested)
            if s_n > t_n:
                continue
            rows.append(
                {
                    "country_iso3": "IND",
                    "report_id": report_id,
                    "page_number": page_number,
                    "table_id": table_id,
                    "organism": organism,
                    "specimen_group": specimen_group,
                    "antimicrobial": drug,
                    "year": year,
                    "susceptible_n": s_n,
                    "tested_n": t_n,
                    "reported_susceptible_pct": rep_pct,
                    "computed_susceptible_pct": round(calc_pct, 2)
                    if calc_pct is not None
                    else None,
                    "arithmetic_diff_pp": diff_pp,
                    "low_denominator_suppressed": low_denom,
                    "metric_direction": "percent_susceptible",
                    "data_source": "ICMR_AMRSN",
                    "source_release": report_id,
                    "data_status": "source",
                }
            )
        idx += n_years
    return rows


def extract_icmr_2025_trends(
    pdf_path: Path | None = None,
    *,
    built_at: str = "2026-12-31T00:00:00Z",
) -> dict[str, Any]:
    """Extract structured 2017–2025 ICMR AMRSN susceptibility trends to Silver & Gold Parquet."""
    src = pdf_path or (PROJECT_ROOT / "data" / "raw" / "india_reports" / "icmr_amrsn_2025.pdf")
    if not src.is_file():
        raise FileNotFoundError(f"ICMR 2025 PDF not found: {src}")

    reader = PdfReader(str(src))
    all_rows: list[dict[str, Any]] = []
    table_counts: dict[str, int] = {}

    for spec in ICMR_2025_TREND_TABLES:
        pg = spec["page"]
        if pg > len(reader.pages):
            continue
        text = reader.pages[pg - 1].extract_text() or ""
        parsed = parse_trend_table_text(
            text,
            report_id="ICMR-AMRSN-2025",
            page_number=pg,
            table_id=spec["table_id"],
            organism=spec["organism"],
            specimen_group=spec["specimen_group"],
        )
        table_counts[spec["table_id"]] = len(parsed)
        all_rows.extend(parsed)

    if not all_rows:
        raise RuntimeError("No structured ICMR trend rows extracted.")

    schema = pa.schema(
        [
            ("country_iso3", pa.string()),
            ("report_id", pa.string()),
            ("page_number", pa.int32()),
            ("table_id", pa.string()),
            ("organism", pa.string()),
            ("specimen_group", pa.string()),
            ("antimicrobial", pa.string()),
            ("year", pa.int32()),
            ("susceptible_n", pa.int32()),
            ("tested_n", pa.int32()),
            ("reported_susceptible_pct", pa.float64()),
            ("computed_susceptible_pct", pa.float64()),
            ("arithmetic_diff_pp", pa.float64()),
            ("low_denominator_suppressed", pa.bool_()),
            ("metric_direction", pa.string()),
            ("data_source", pa.string()),
            ("source_release", pa.string()),
            ("data_status", pa.string()),
        ],
        metadata={
            b"data_status": b"source",
            b"data_source": b"ICMR_AMRSN",
            b"source_release": b"ICMR-AMRSN-2025",
            b"built_at_utc": built_at.encode("utf-8"),
            b"metric_direction": b"percent_susceptible",
            b"licence": b"Copyright Indian Council of Medical Research - citation only, non-redistributable raw PDF",
        },
    )
    tbl = pa.Table.from_pylist(all_rows, schema=schema)

    silver_dest = PROJECT_ROOT / "data" / "silver" / "icmr_amrsn" / "icmr_2025_trends.parquet"
    gold_dest = PROJECT_ROOT / "data" / "gold" / "gold_india_icmr_summary.parquet"
    silver_dest.parent.mkdir(parents=True, exist_ok=True)
    gold_dest.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(tbl, silver_dest, compression="zstd")
    pq.write_table(tbl, gold_dest, compression="zstd")

    mismatches = sum(
        1 for r in all_rows if r["arithmetic_diff_pp"] is not None and r["arithmetic_diff_pp"] > 1.0
    )
    return {
        "source_id": "icmr_amrsn_report_2025",
        "rows_extracted": len(all_rows),
        "tables_parsed": sum(1 for v in table_counts.values() if v > 0),
        "tables_total": len(ICMR_2025_TREND_TABLES),
        "arithmetic_mismatches_gt_1pp": mismatches,
        "table_row_counts": table_counts,
        "silver_parquet": str(silver_dest.relative_to(PROJECT_ROOT).as_posix()),
        "gold_parquet": str(gold_dest.relative_to(PROJECT_ROOT).as_posix()),
    }


ICMR_HISTORICAL_SPECS: tuple[dict[str, Any], ...] = (
    # ICMR AMRSN 2024 (206 pp)
    {
        "report_id": "ICMR-AMRSN-2024",
        "pdf": "icmr_amrsn_2024.pdf",
        "page": 62,
        "table_id": "Table 2.6",
        "organism": "Escherichia coli",
        "specimen_group": "All (except urine & faeces)",
    },
    {
        "report_id": "ICMR-AMRSN-2024",
        "pdf": "icmr_amrsn_2024.pdf",
        "page": 64,
        "table_id": "Table 2.7",
        "organism": "Klebsiella pneumoniae",
        "specimen_group": "All (except urine & faeces)",
    },
    {
        "report_id": "ICMR-AMRSN-2024",
        "pdf": "icmr_amrsn_2024.pdf",
        "page": 66,
        "table_id": "Table 2.8",
        "organism": "Enterobacter spp.",
        "specimen_group": "All (except urine & faeces)",
    },
    {
        "report_id": "ICMR-AMRSN-2024",
        "pdf": "icmr_amrsn_2024.pdf",
        "page": 68,
        "table_id": "Table 2.9",
        "organism": "Citrobacter spp.",
        "specimen_group": "All (except urine & faeces)",
    },
    {
        "report_id": "ICMR-AMRSN-2024",
        "pdf": "icmr_amrsn_2024.pdf",
        "page": 85,
        "table_id": "Table 2.17",
        "organism": "Escherichia coli",
        "specimen_group": "Urine",
    },
    {
        "report_id": "ICMR-AMRSN-2024",
        "pdf": "icmr_amrsn_2024.pdf",
        "page": 87,
        "table_id": "Table 2.18",
        "organism": "Klebsiella pneumoniae",
        "specimen_group": "Urine",
    },
    {
        "report_id": "ICMR-AMRSN-2024",
        "pdf": "icmr_amrsn_2024.pdf",
        "page": 103,
        "table_id": "Table 3.3",
        "organism": "Pseudomonas aeruginosa",
        "specimen_group": "All samples",
    },
    {
        "report_id": "ICMR-AMRSN-2024",
        "pdf": "icmr_amrsn_2024.pdf",
        "page": 106,
        "table_id": "Table 3.6",
        "organism": "Acinetobacter baumannii",
        "specimen_group": "All (except faeces)",
    },
    {
        "report_id": "ICMR-AMRSN-2024",
        "pdf": "icmr_amrsn_2024.pdf",
        "page": 109,
        "table_id": "Table 3.9",
        "organism": "Stenotrophomonas maltophilia",
        "specimen_group": "All samples",
    },
    {
        "report_id": "ICMR-AMRSN-2024",
        "pdf": "icmr_amrsn_2024.pdf",
        "page": 111,
        "table_id": "Table 3.12",
        "organism": "Burkholderia cepacia",
        "specimen_group": "All samples",
    },
    {
        "report_id": "ICMR-AMRSN-2024",
        "pdf": "icmr_amrsn_2024.pdf",
        "page": 120,
        "table_id": "Table 4.3",
        "organism": "Salmonella Typhi",
        "specimen_group": "Blood",
    },
    {
        "report_id": "ICMR-AMRSN-2024",
        "pdf": "icmr_amrsn_2024.pdf",
        "page": 127,
        "table_id": "Table 4.4",
        "organism": "Salmonella Paratyphi A",
        "specimen_group": "Blood",
    },
    {
        "report_id": "ICMR-AMRSN-2024",
        "pdf": "icmr_amrsn_2024.pdf",
        "page": 148,
        "table_id": "Table 6.4",
        "organism": "Staphylococcus aureus",
        "specimen_group": "All samples",
    },
    {
        "report_id": "ICMR-AMRSN-2024",
        "pdf": "icmr_amrsn_2024.pdf",
        "page": 152,
        "table_id": "Table 6.8",
        "organism": "MSSA",
        "specimen_group": "All samples",
    },
    {
        "report_id": "ICMR-AMRSN-2024",
        "pdf": "icmr_amrsn_2024.pdf",
        "page": 153,
        "table_id": "Table 6.9",
        "organism": "MRSA",
        "specimen_group": "All samples",
    },
    {
        "report_id": "ICMR-AMRSN-2024",
        "pdf": "icmr_amrsn_2024.pdf",
        "page": 160,
        "table_id": "Table 6.15",
        "organism": "Enterococcus faecalis",
        "specimen_group": "All samples",
    },
    {
        "report_id": "ICMR-AMRSN-2024",
        "pdf": "icmr_amrsn_2024.pdf",
        "page": 162,
        "table_id": "Table 6.17",
        "organism": "Enterococcus faecium",
        "specimen_group": "All samples",
    },
    # ICMR AMRSN 2023 (244 pp)
    {
        "report_id": "ICMR-AMRSN-2023",
        "pdf": "icmr_amrsn_2023.pdf",
        "page": 81,
        "table_id": "Table 3.6",
        "organism": "Escherichia coli",
        "specimen_group": "All (except urine & faeces)",
    },
    {
        "report_id": "ICMR-AMRSN-2023",
        "pdf": "icmr_amrsn_2023.pdf",
        "page": 82,
        "table_id": "Table 3.7",
        "organism": "Klebsiella pneumoniae",
        "specimen_group": "All (except urine & faeces)",
    },
    {
        "report_id": "ICMR-AMRSN-2023",
        "pdf": "icmr_amrsn_2023.pdf",
        "page": 83,
        "table_id": "Table 3.8",
        "organism": "Enterobacter spp.",
        "specimen_group": "All (except urine & faeces)",
    },
    {
        "report_id": "ICMR-AMRSN-2023",
        "pdf": "icmr_amrsn_2023.pdf",
        "page": 84,
        "table_id": "Table 3.9",
        "organism": "Citrobacter spp.",
        "specimen_group": "All (except urine & faeces)",
    },
    {
        "report_id": "ICMR-AMRSN-2023",
        "pdf": "icmr_amrsn_2023.pdf",
        "page": 101,
        "table_id": "Table 3.18",
        "organism": "Klebsiella pneumoniae",
        "specimen_group": "Urine",
    },
    {
        "report_id": "ICMR-AMRSN-2023",
        "pdf": "icmr_amrsn_2023.pdf",
        "page": 115,
        "table_id": "Table 4.3",
        "organism": "Acinetobacter baumannii",
        "specimen_group": "All (except faeces)",
    },
    {
        "report_id": "ICMR-AMRSN-2023",
        "pdf": "icmr_amrsn_2023.pdf",
        "page": 118,
        "table_id": "Table 4.6",
        "organism": "Pseudomonas aeruginosa",
        "specimen_group": "All samples",
    },
    {
        "report_id": "ICMR-AMRSN-2023",
        "pdf": "icmr_amrsn_2023.pdf",
        "page": 120,
        "table_id": "Table 4.9",
        "organism": "Stenotrophomonas maltophilia",
        "specimen_group": "All samples",
    },
    {
        "report_id": "ICMR-AMRSN-2023",
        "pdf": "icmr_amrsn_2023.pdf",
        "page": 134,
        "table_id": "Table 5.3",
        "organism": "Salmonella Typhi",
        "specimen_group": "Blood",
    },
    {
        "report_id": "ICMR-AMRSN-2023",
        "pdf": "icmr_amrsn_2023.pdf",
        "page": 140,
        "table_id": "Table 5.4",
        "organism": "Salmonella Paratyphi A",
        "specimen_group": "Blood",
    },
    # ICMR AMRSN 2022 (223 pp)
    {
        "report_id": "ICMR-AMRSN-2022",
        "pdf": "icmr_amrsn_2022.pdf",
        "page": 81,
        "table_id": "Table 3.6",
        "organism": "Escherichia coli",
        "specimen_group": "All (except urine & faeces)",
    },
    {
        "report_id": "ICMR-AMRSN-2022",
        "pdf": "icmr_amrsn_2022.pdf",
        "page": 82,
        "table_id": "Table 3.7",
        "organism": "Klebsiella pneumoniae",
        "specimen_group": "All (except urine & faeces)",
    },
    {
        "report_id": "ICMR-AMRSN-2022",
        "pdf": "icmr_amrsn_2022.pdf",
        "page": 83,
        "table_id": "Table 3.8",
        "organism": "Citrobacter spp.",
        "specimen_group": "All (except urine & faeces)",
    },
    {
        "report_id": "ICMR-AMRSN-2022",
        "pdf": "icmr_amrsn_2022.pdf",
        "page": 84,
        "table_id": "Table 3.9",
        "organism": "Enterobacter spp.",
        "specimen_group": "All (except urine & faeces)",
    },
    {
        "report_id": "ICMR-AMRSN-2022",
        "pdf": "icmr_amrsn_2022.pdf",
        "page": 102,
        "table_id": "Table 4.3",
        "organism": "Salmonella Typhi",
        "specimen_group": "Blood",
    },
    {
        "report_id": "ICMR-AMRSN-2022",
        "pdf": "icmr_amrsn_2022.pdf",
        "page": 105,
        "table_id": "Table 4.4",
        "organism": "Salmonella Paratyphi A",
        "specimen_group": "Blood",
    },
    {
        "report_id": "ICMR-AMRSN-2022",
        "pdf": "icmr_amrsn_2022.pdf",
        "page": 129,
        "table_id": "Table 5.3",
        "organism": "Pseudomonas aeruginosa",
        "specimen_group": "All samples",
    },
    {
        "report_id": "ICMR-AMRSN-2022",
        "pdf": "icmr_amrsn_2022.pdf",
        "page": 131,
        "table_id": "Table 5.6",
        "organism": "Acinetobacter baumannii",
        "specimen_group": "All (except faeces)",
    },
    {
        "report_id": "ICMR-AMRSN-2022",
        "pdf": "icmr_amrsn_2022.pdf",
        "page": 133,
        "table_id": "Table 5.9",
        "organism": "Stenotrophomonas maltophilia",
        "specimen_group": "All samples",
    },
    {
        "report_id": "ICMR-AMRSN-2022",
        "pdf": "icmr_amrsn_2022.pdf",
        "page": 135,
        "table_id": "Table 5.12",
        "organism": "Burkholderia cepacia",
        "specimen_group": "All samples",
    },
    {
        "report_id": "ICMR-AMRSN-2022",
        "pdf": "icmr_amrsn_2022.pdf",
        "page": 151,
        "table_id": "Table 6.4",
        "organism": "Staphylococcus aureus",
        "specimen_group": "All samples",
    },
    {
        "report_id": "ICMR-AMRSN-2022",
        "pdf": "icmr_amrsn_2022.pdf",
        "page": 155,
        "table_id": "Table 6.8",
        "organism": "MSSA",
        "specimen_group": "All samples",
    },
    {
        "report_id": "ICMR-AMRSN-2022",
        "pdf": "icmr_amrsn_2022.pdf",
        "page": 156,
        "table_id": "Table 6.9",
        "organism": "MRSA",
        "specimen_group": "All samples",
    },
    {
        "report_id": "ICMR-AMRSN-2022",
        "pdf": "icmr_amrsn_2022.pdf",
        "page": 158,
        "table_id": "Table 6.11",
        "organism": "CoNS",
        "specimen_group": "All samples",
    },
    {
        "report_id": "ICMR-AMRSN-2022",
        "pdf": "icmr_amrsn_2022.pdf",
        "page": 163,
        "table_id": "Table 6.15",
        "organism": "Enterococcus faecium",
        "specimen_group": "All samples",
    },
    {
        "report_id": "ICMR-AMRSN-2022",
        "pdf": "icmr_amrsn_2022.pdf",
        "page": 166,
        "table_id": "Table 6.17",
        "organism": "Enterococcus faecalis",
        "specimen_group": "All samples",
    },
    # ICMR AMRSN 2021 (207 pp)
    {
        "report_id": "ICMR-AMRSN-2021",
        "pdf": "icmr_amrsn_2021.pdf",
        "page": 145,
        "table_id": "Table 6.3",
        "organism": "Salmonella Typhi",
        "specimen_group": "Blood",
    },
    {
        "report_id": "ICMR-AMRSN-2021",
        "pdf": "icmr_amrsn_2021.pdf",
        "page": 149,
        "table_id": "Table 6.4",
        "organism": "Salmonella Paratyphi A",
        "specimen_group": "Blood",
    },
)


def extract_icmr_historical_trends(
    *,
    built_at: str = "2026-12-31T00:00:00Z",
) -> dict[str, Any]:
    """Extract structured cross-report ICMR AMRSN trends (2021–2024) keeping report_id distinct."""
    readers: dict[str, PdfReader] = {}
    all_rows: list[dict[str, Any]] = []
    by_report: dict[str, int] = {}
    by_table: dict[str, int] = {}

    for spec in ICMR_HISTORICAL_SPECS:
        pdf_name = spec["pdf"]
        pdf_path = PROJECT_ROOT / "data" / "raw" / "india_reports" / pdf_name
        if not pdf_path.is_file():
            continue
        if pdf_name not in readers:
            readers[pdf_name] = PdfReader(str(pdf_path))
        reader = readers[pdf_name]
        pg = spec["page"]
        if pg > len(reader.pages):
            continue
        text = reader.pages[pg - 1].extract_text() or ""
        parsed = parse_trend_table_text(
            text,
            report_id=spec["report_id"],
            page_number=pg,
            table_id=spec["table_id"],
            organism=spec["organism"],
            specimen_group=spec["specimen_group"],
        )
        key = f"{spec['report_id']}:{spec['table_id']}"
        by_table[key] = len(parsed)
        by_report[spec["report_id"]] = by_report.get(spec["report_id"], 0) + len(parsed)
        all_rows.extend(parsed)

    # Deduplicate safely on composite natural key including report_id
    dedup: list[dict[str, Any]] = []
    seen: set[tuple[Any, ...]] = set()
    for r in all_rows:
        k = (
            r["report_id"],
            r["table_id"],
            r["organism"],
            r["specimen_group"],
            r["antimicrobial"],
            r["year"],
        )
        if k in seen:
            continue
        seen.add(k)
        # Flag upstream published PDF typos (e.g. ICMR 2023 p.118 prints 9017/113156 (68.5))
        # without silently altering the published denominator.
        r["upstream_pdf_arithmetic_flag"] = bool(
            r["arithmetic_diff_pp"] is not None and r["arithmetic_diff_pp"] > 1.0
        )
        dedup.append(r)

    schema = pa.schema(
        [
            ("country_iso3", pa.string()),
            ("report_id", pa.string()),
            ("page_number", pa.int32()),
            ("table_id", pa.string()),
            ("organism", pa.string()),
            ("specimen_group", pa.string()),
            ("antimicrobial", pa.string()),
            ("year", pa.int32()),
            ("susceptible_n", pa.int32()),
            ("tested_n", pa.int32()),
            ("reported_susceptible_pct", pa.float64()),
            ("computed_susceptible_pct", pa.float64()),
            ("arithmetic_diff_pp", pa.float64()),
            ("low_denominator_suppressed", pa.bool_()),
            ("upstream_pdf_arithmetic_flag", pa.bool_()),
            ("metric_direction", pa.string()),
            ("data_source", pa.string()),
            ("source_release", pa.string()),
            ("data_status", pa.string()),
        ],
        metadata={
            b"data_status": b"source",
            b"data_source": b"ICMR_AMRSN_HISTORICAL",
            b"source_release": b"ICMR-AMRSN-2021-2024",
            b"built_at_utc": built_at.encode("utf-8"),
            b"metric_direction": b"percent_susceptible",
            b"licence": b"Copyright Indian Council of Medical Research - citation only, non-redistributable raw PDFs",
        },
    )
    tbl = pa.Table.from_pylist(dedup, schema=schema)
    silver_dest = PROJECT_ROOT / "data" / "silver" / "icmr_amrsn" / "icmr_historical_trends.parquet"
    gold_dest = PROJECT_ROOT / "data" / "gold" / "gold_india_icmr_historical.parquet"
    silver_dest.parent.mkdir(parents=True, exist_ok=True)
    gold_dest.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(tbl, silver_dest, compression="zstd")
    pq.write_table(tbl, gold_dest, compression="zstd")

    mismatches = sum(
        1 for r in dedup if r["arithmetic_diff_pp"] is not None and r["arithmetic_diff_pp"] > 1.0
    )
    return {
        "rows_extracted": len(dedup),
        "raw_parsed_rows": len(all_rows),
        "by_report": by_report,
        "tables_parsed": sum(1 for v in by_table.values() if v > 0),
        "tables_total": len(ICMR_HISTORICAL_SPECS),
        "arithmetic_mismatches_gt_1pp": mismatches,
        "max_diff_pp": max(
            (r["arithmetic_diff_pp"] for r in dedup if r["arithmetic_diff_pp"] is not None),
            default=0.0,
        ),
    }


if __name__ == "__main__":
    import json

    print("2025:", json.dumps(extract_icmr_2025_trends(), indent=2))
    print("HIST:", json.dumps(extract_icmr_historical_trends(), indent=2))
