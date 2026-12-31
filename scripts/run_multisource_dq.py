#!/usr/bin/env python3
"""Fail-closed multi-source acceptance DQ scorecard.

Every check records:
  name, passed, expected, observed, detail, source_id, executed_at_utc

Exits non-zero if any mandatory check fails. Provides reusable helpers so synthetic
regression tests can verify manifest SHA-256, row-count, conservation, duplicate,
and GLASS-AMR arithmetic checks without requiring the full raw datasets.
"""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]

MANIFEST_PATH_MAP: dict[str, str] = {
    "ncbi_isolates_20261230": "data/raw/ncbi/ncbi_isolates_20261230.parquet",
    "ncbi_ast_20261230": "data/raw/ncbi/ncbi_ast_20261230.parquet",
    "bvbrc_genome_amr_20240913": "data/raw/bvbrc/PATRIC_genomes_AMR.txt",
    "bvbrc_genome_summary_20240913": "data/raw/bvbrc/genome_summary.tsv",
    "who_gho_amr_20261231": "data/raw/glass/who_gho_amr_20261231.csv",
    "who_gho_amc_20261231": "data/raw/glass/who_gho_amc_20261231.csv",
    "who_glass_amu_2016_2024": "data/raw/glass/GLASS-AMU_2016-24_dataset.xlsx",
    "who_glass_amr_bloodstream_2024": "data/raw/glass/who_glass_amr_bloodstream_2024.csv",
    "who_glass_amr_ts_blood_2018_2024": "data/raw/glass/who_glass_amr_ts_blood_2018_2024.csv",
    "ecdc_earsnet_20261231": "data/raw/earsnet/ecdc_earsnet_20261231.csv",
    "icmr_amrsn_report_2025": "data/raw/india_reports/icmr_amrsn_2025.pdf",
    "icmr_amrsn_report_2024": "data/raw/india_reports/icmr_amrsn_2024.pdf",
    "icmr_amrsn_report_2022": "data/raw/india_reports/icmr_amrsn_2022.pdf",
    "card_aro_reference_latest": "data/raw/card/card_data_latest.tar.bz2",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def make_check(
    name: str,
    passed: bool,
    expected: Any,
    observed: Any,
    detail: str,
    source_id: str,
) -> dict[str, Any]:
    return {
        "name": name,
        "passed": bool(passed),
        "expected": expected,
        "observed": observed,
        "detail": detail,
        "source_id": source_id,
        "executed_at_utc": _utc_now(),
    }


def _count_raw_rows(path: Path) -> int | None:
    suffix = path.suffix.lower()
    if suffix == ".parquet":
        return int(pq.read_metadata(path).num_rows)
    if suffix in {".csv", ".tsv", ".txt"}:
        delim = "\t" if suffix in {".tsv", ".txt"} else ","
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle, delimiter=delim)
            next(reader, None)
            return sum(1 for row in reader if any(cell.strip() for cell in row))
    return None


def verify_manifest_entries(
    manifest_csv: Path,
    root: Path,
    path_map: dict[str, str],
) -> list[dict[str, Any]]:
    """Verify SHA-256 and exact raw row counts (where tabular) against docs/source_manifest.csv."""
    checks: list[dict[str, Any]] = []
    with manifest_csv.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            sid = row.get("source_id", "").strip()
            rel = path_map.get(sid)
            if rel is None:
                continue
            target = root / rel
            if not target.is_file():
                checks.append(
                    make_check(
                        f"manifest_file_present_{sid}",
                        False,
                        rel,
                        "missing",
                        f"Registered raw file is missing on disk: {rel}",
                        sid,
                    )
                )
                continue
            actual_sha = sha256_file(target)
            expected_sha = row.get("sha256", "").strip()
            checks.append(
                make_check(
                    f"manifest_sha256_{sid}",
                    actual_sha == expected_sha,
                    expected_sha,
                    actual_sha,
                    "Manifest SHA-256 must match bitwise SHA-256 of immutable local raw file.",
                    sid,
                )
            )
            if target.suffix.lower() in {".parquet", ".csv", ".tsv", ".txt"}:
                actual_rows = _count_raw_rows(target)
                expected_rows = (
                    int(row["row_count"]) if row.get("row_count", "").isdigit() else None
                )
                checks.append(
                    make_check(
                        f"manifest_row_count_{sid}",
                        actual_rows == expected_rows,
                        expected_rows,
                        actual_rows,
                        "Manifest row_count must equal actual raw source record count.",
                        sid,
                    )
                )
    return checks


def check_glass_amr_arithmetic(parquet_path: Path, *, tolerance_pp: float = 1.0) -> dict[str, Any]:
    """Assert |reported_resistance_pct - (resistant_count / tested_count * 100)| <= tolerance_pp."""
    con = duckdb.connect(":memory:")
    p = parquet_path.resolve().as_posix().replace("'", "''")
    mismatches = int(
        con.execute(
            f"""
            SELECT COUNT(*) FROM read_parquet('{p}')
            WHERE tested_count > 0
              AND resistant_count IS NOT NULL
              AND reported_resistance_pct IS NOT NULL
              AND ABS(reported_resistance_pct - (CAST(resistant_count AS DOUBLE) * 100.0 / CAST(tested_count AS DOUBLE))) > {tolerance_pp}
            """
        ).fetchone()[0]
    )
    return make_check(
        "glass_amr_percentage_arithmetic",
        mismatches == 0,
        0,
        mismatches,
        f"Reported resistance % must match resistant/tested*100 within ±{tolerance_pp} pp.",
        "who_glass_amr_portal_sample",
    )


def run_scorecard(root: Path = ROOT) -> dict[str, Any]:
    gold = root / "data" / "gold"
    silver = root / "data" / "silver"
    bronze = root / "data" / "bronze"
    manifest = root / "docs" / "source_manifest.csv"

    con = duckdb.connect(":memory:", config={"memory_limit": "2GB"})
    checks: list[dict[str, Any]] = []

    # 1. Manifest SHA-256 + raw row-count reconciliation
    checks.extend(verify_manifest_entries(manifest, root, MANIFEST_PATH_MAP))

    # 2. ECDC EARS-Net conservation, uniqueness, pathogens, ISO-3, arithmetic, Wilson CIs
    raw_en = (root / "data/raw/earsnet/ecdc_earsnet_20261231.csv").as_posix()
    brz_en = (bronze / "earsnet_20261231/ecdc_earsnet.parquet").as_posix()
    gld_en = (gold / "gold_benchmark_earsnet.parquet").as_posix()
    raw_en_n = int(
        con.execute(f"SELECT COUNT(*) FROM read_csv_auto('{raw_en}', header=true)").fetchone()[0]
    )
    brz_en_n = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{brz_en}')").fetchone()[0])
    en_non_pipe = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{brz_en}') WHERE Population NOT LIKE '%|%'"
        ).fetchone()[0]
    )
    en_rows, en_dist = con.execute(
        f"SELECT COUNT(*), COUNT(DISTINCT (COALESCE(country_iso3,''), year, pathogen, COALESCE(antimicrobial,''))) "
        f"FROM read_parquet('{gld_en}')"
    ).fetchone()
    en_bad_denom = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{gld_en}') "
            "WHERE resistant_count IS NOT NULL AND tested_count IS NOT NULL AND resistant_count > tested_count"
        ).fetchone()[0]
    )
    en_bad_ci = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{gld_en}') WHERE ci_low < 0 OR ci_high > 100 OR ci_low > ci_high"
        ).fetchone()[0]
    )
    en_pathogens = int(
        con.execute(f"SELECT COUNT(DISTINCT pathogen) FROM read_parquet('{gld_en}')").fetchone()[0]
    )
    en_unmapped = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{gld_en}') WHERE country_iso3 IS NULL"
        ).fetchone()[0]
    )
    en_pct_diff = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{gld_en}') "
            "WHERE tested_count > 0 AND resistant_count IS NOT NULL AND reported_resistance_pct IS NOT NULL "
            "AND ABS(reported_resistance_pct - (CAST(resistant_count AS DOUBLE) * 100.0 / CAST(tested_count AS DOUBLE))) > 1.0"
        ).fetchone()[0]
    )
    checks.extend(
        [
            make_check(
                "earsnet_raw_to_bronze_conserved",
                raw_en_n == brz_en_n,
                raw_en_n,
                brz_en_n,
                "All ECDC raw rows preserved in Bronze.",
                "ecdc_earsnet_20261231",
            ),
            make_check(
                "earsnet_no_unparsed_population",
                en_non_pipe == 0,
                0,
                en_non_pipe,
                "All ECDC Population values contain pathogen|drug delimiter.",
                "ecdc_earsnet_20261231",
            ),
            make_check(
                "earsnet_gold_key_unique",
                en_rows == en_dist,
                en_rows,
                en_dist,
                "country_iso3 x year x pathogen x antimicrobial is unique.",
                "ecdc_earsnet_20261231",
            ),
            make_check(
                "earsnet_all_8_pathogens_present",
                en_pathogens == 8,
                8,
                en_pathogens,
                "All 8 EARS-Net invasive pathogens present.",
                "ecdc_earsnet_20261231",
            ),
            make_check(
                "earsnet_denominators_valid",
                en_bad_denom == 0,
                0,
                en_bad_denom,
                "resistant_count <= tested_count.",
                "ecdc_earsnet_20261231",
            ),
            make_check(
                "earsnet_wilson_ci_valid",
                en_bad_ci == 0,
                0,
                en_bad_ci,
                "0 <= ci_low <= ci_high <= 100.",
                "ecdc_earsnet_20261231",
            ),
            make_check(
                "earsnet_all_countries_iso3_mapped",
                en_unmapped == 0,
                0,
                en_unmapped,
                "EL->GRC, UK->GBR, LI->LIE mapped.",
                "ecdc_earsnet_20261231",
            ),
            make_check(
                "earsnet_percentage_arithmetic",
                en_pct_diff == 0,
                0,
                en_pct_diff,
                "Reported % matches resistant/tested*100 within ±1.0 pp.",
                "ecdc_earsnet_20261231",
            ),
        ]
    )

    # 3. BV-BRC strict parse report conservation + Silver->Gold aggregate sum + null phenotype preserved
    bv_rep_path = silver / "bvbrc_20240913/quarantine/bvbrc_ingest_report.json"
    bv_rep = json.loads(bv_rep_path.read_text(encoding="utf-8")) if bv_rep_path.is_file() else {}
    brz_bv = (bronze / "bvbrc_20240913/bvbrc_genome_amr.parquet").as_posix()
    gld_bv = (gold / "gold_bvbrc_amr_summary.parquet").as_posix()
    bv_conserved = bool(
        bv_rep
        and bv_rep.get("raw_rows")
        == bv_rep.get("accepted_rows", -1) + bv_rep.get("quarantined_rows", -1)
    )
    bv_gold_sum = int(
        con.execute(
            f"SELECT COALESCE(SUM(total_obs_n), 0) FROM read_parquet('{gld_bv}')"
        ).fetchone()[0]
    )
    bv_brz_n = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{brz_bv}')").fetchone()[0])
    bv_null_ab = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{brz_bv}') WHERE antibiotic IS NULL OR trim(antibiotic) = ''"
        ).fetchone()[0]
    )
    bv_null_pheno = int(
        con.execute(
            f"SELECT COALESCE(SUM(null_phenotype_n), 0) FROM read_parquet('{gld_bv}')"
        ).fetchone()[0]
    )
    bv_bad_denom = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{gld_bv}') WHERE resistant_n > tested_definitive_n"
        ).fetchone()[0]
    )
    gs_raw = (root / "data/raw/bvbrc/genome_summary.tsv").as_posix()
    gs_rows, gs_dist = con.execute(
        f"SELECT COUNT(*), COUNT(DISTINCT genome_id) FROM read_csv('{gs_raw}', delim='\t', header=true, all_varchar=true, strict_mode=true)"
    ).fetchone()
    checks.extend(
        [
            make_check(
                "bvbrc_strict_raw_conservation",
                bv_conserved,
                bv_rep.get("raw_rows"),
                {
                    "accepted": bv_rep.get("accepted_rows"),
                    "quarantined": bv_rep.get("quarantined_rows"),
                    "mode": bv_rep.get("parse_mode"),
                },
                "raw_rows == accepted_rows + quarantined_rows (no silent ignore_errors).",
                "bvbrc_genome_amr_20240913",
            ),
            make_check(
                "bvbrc_bronze_to_gold_sum_conserved",
                bv_gold_sum == bv_brz_n,
                bv_brz_n,
                bv_gold_sum,
                "SUM(gold.total_obs_n) equals Bronze AMR rows.",
                "bvbrc_genome_amr_20240913",
            ),
            make_check(
                "bvbrc_no_missing_antibiotic",
                bv_null_ab == 0,
                0,
                bv_null_ab,
                "All BV-BRC rows carry non-empty antibiotic identifier.",
                "bvbrc_genome_amr_20240913",
            ),
            make_check(
                "bvbrc_null_phenotype_preserved",
                bv_null_pheno > 0,
                ">0 (MIC-only rows not coerced)",
                bv_null_pheno,
                "Missing categorical phenotypes remain null/counted separately.",
                "bvbrc_genome_amr_20240913",
            ),
            make_check(
                "bvbrc_denominators_valid",
                bv_bad_denom == 0,
                0,
                bv_bad_denom,
                "resistant_n <= tested_definitive_n.",
                "bvbrc_genome_amr_20240913",
            ),
            make_check(
                "bvbrc_genome_summary_pk_unique",
                gs_rows == gs_dist,
                gs_rows,
                gs_dist,
                "genome_summary.tsv genome_id is unique.",
                "bvbrc_genome_summary_20240913",
            ),
        ]
    )

    # 4. WHO GHO AMR & AMC disjointness + GLASS-AMU & GLASS-AMR arithmetic
    wa = (gold / "gold_who_gho_amr.parquet").as_posix()
    wc = (gold / "gold_who_gho_amc.parquet").as_posix()
    wa_overlap = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{wa}') WHERE indicator_code LIKE 'GLASSAMC%'"
        ).fetchone()[0]
    )
    wc_n = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{wc}')").fetchone()[0])
    wa_n = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{wa}')").fetchone()[0])
    atc4_n = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{(gold / 'gold_glass_amu_atc4.parquet').as_posix()}')"
        ).fetchone()[0]
    )
    aware_n = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{(gold / 'gold_glass_amu_aware.parquet').as_posix()}')"
        ).fetchone()[0]
    )
    ctx_n = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{(gold / 'gold_glass_amu_context.parquet').as_posix()}')"
        ).fetchone()[0]
    )
    gamr_path = gold / "gold_glass_amr_sample.parquet"
    gamr_bad = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{gamr_path.as_posix()}') "
            "WHERE tested_count IS NOT NULL AND resistant_count IS NOT NULL AND resistant_count > tested_count"
        ).fetchone()[0]
    )
    checks.extend(
        [
            make_check(
                "who_gho_amr_nonempty",
                wa_n > 0,
                ">0",
                wa_n,
                "WHO GHO AMR indicators loaded.",
                "who_gho_amr_20261231",
            ),
            make_check(
                "who_gho_amc_nonempty",
                wc_n > 0,
                ">0",
                wc_n,
                "WHO GHO AMC indicators loaded.",
                "who_gho_amc_20261231",
            ),
            make_check(
                "who_amr_amc_domains_disjoint",
                wa_overlap == 0,
                0,
                wa_overlap,
                "Zero AMC indicators mixed into AMR table.",
                "who_gho_amr_20261231",
            ),
            make_check(
                "glass_amu_excel_row_conservation",
                (atc4_n + aware_n + ctx_n) == 60591,
                60591,
                atc4_n + aware_n + ctx_n,
                "GLASS-AMU parsed ATC4+AWaRe+context equals manifest row count.",
                "who_glass_amu_2016_2024",
            ),
            make_check(
                "glass_amr_sample_valid_counts",
                gamr_bad == 0,
                0,
                gamr_bad,
                "resistant_count <= tested_count.",
                "who_glass_amr_portal_sample",
            ),
            check_glass_amr_arithmetic(gamr_path, tolerance_pp=1.0),
        ]
    )

    # 5. CARD/ARO composite PK (ARO Accession, Model ID) unique & non-null
    card_slv = (silver / "card_aro/aro_index.parquet").as_posix()
    card_n, card_dist_pk, card_dist_aro, card_null = con.execute(
        f'SELECT COUNT(*), COUNT(DISTINCT ("ARO Accession", "Model ID")), '
        f'COUNT(DISTINCT "ARO Accession"), '
        f'COUNT(*) FILTER (WHERE "ARO Accession" IS NULL OR trim("ARO Accession") = \'\' '
        f'OR "Model ID" IS NULL OR trim("Model ID") = \'\') '
        f"FROM read_parquet('{card_slv}')"
    ).fetchone()
    checks.append(
        make_check(
            "card_aro_composite_pk_unique_non_null",
            card_n == card_dist_pk and card_null == 0 and card_n > 5000,
            {"unique_aro_model_pairs": card_n, "null_keys": 0},
            {
                "rows": card_n,
                "distinct_aro_model_pairs": card_dist_pk,
                "distinct_aro_accessions": card_dist_aro,
                "shared_aro_multi_model": card_n - card_dist_aro,
                "null_keys": card_null,
            },
            "Composite key (ARO Accession, Model ID) must be unique and non-null.",
            "card_aro_reference_latest",
        )
    )

    # 6. Gold Parquet provenance metadata consistency (data_status == 'source' & non-empty release)
    bad_meta: list[str] = []
    for p in sorted(gold.glob("*.parquet")):
        meta = pq.ParquetFile(p).schema_arrow.metadata or {}
        st = meta.get(b"data_status", b"").decode("utf-8", errors="replace")
        sr = meta.get(b"source_release", b"").decode("utf-8", errors="replace")
        if st != "source" or not sr:
            bad_meta.append(f"{p.name}(status={st!r},release={sr!r})")
    checks.append(
        make_check(
            "gold_parquet_provenance_consistent",
            len(bad_meta) == 0,
            [],
            bad_meta,
            "Every Gold Parquet mart carries data_status='source' and non-empty source_release.",
            "gold_release",
        )
    )

    failed = [c["name"] for c in checks if not c["passed"]]
    return {
        "scorecard_version": "2.0-audit-remediated",
        "built_at_utc": _utc_now(),
        "passed": not failed,
        "checks_passed": len(checks) - len(failed),
        "checks_total": len(checks),
        "failed_checks": failed,
        "checks": checks,
    }


def main() -> int:
    scorecard = run_scorecard(ROOT)
    out = ROOT / "data" / "gold" / "multisource_dq_scorecard.json"
    out.write_text(json.dumps(scorecard, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(scorecard, indent=2))
    return 0 if scorecard["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
