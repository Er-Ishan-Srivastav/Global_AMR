#!/usr/bin/env python3
"""Fail-closed multi-source DQ scorecard across ECDC, WHO GHO, GLASS-AMU, GLASS-AMR, BV-BRC & CARD."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "data" / "gold"
SILVER = ROOT / "data" / "silver"


def main() -> int:
    con = duckdb.connect(":memory:", config={"memory_limit": "2GB"})
    checks: list[dict[str, Any]] = []

    def add(name: str, passed: bool, observed: Any, detail: str) -> None:
        checks.append(
            {"name": name, "passed": bool(passed), "observed": observed, "detail": detail}
        )

    # 1. ECDC EARS-Net
    en = GOLD / "gold_benchmark_earsnet.parquet"
    en_n = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{en.as_posix()}')").fetchone()[0])
    en_bad_denom = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{en.as_posix()}') "
            "WHERE resistant_count IS NOT NULL AND tested_count IS NOT NULL AND resistant_count > tested_count"
        ).fetchone()[0]
    )
    en_bad_ci = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{en.as_posix()}') "
            "WHERE ci_low < 0 OR ci_high > 100 OR ci_low > ci_high"
        ).fetchone()[0]
    )
    en_pathogens = int(
        con.execute(
            f"SELECT COUNT(DISTINCT pathogen) FROM read_parquet('{en.as_posix()}')"
        ).fetchone()[0]
    )
    en_unmapped_iso3 = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{en.as_posix()}') WHERE country_iso3 IS NULL"
        ).fetchone()[0]
    )
    add(
        "earsnet_all_8_pathogens_present",
        en_pathogens == 8,
        en_pathogens,
        "All 8 EARS-Net invasive pathogens.",
    )
    add(
        "earsnet_denominators_valid",
        en_bad_denom == 0,
        en_bad_denom,
        "resistant_count <= tested_count.",
    )
    add("earsnet_wilson_ci_valid", en_bad_ci == 0, en_bad_ci, "0 <= ci_low <= ci_high <= 100.")
    add(
        "earsnet_all_countries_iso3_mapped",
        en_unmapped_iso3 == 0,
        en_unmapped_iso3,
        "EL->GRC, UK->GBR, LI->LIE mapped.",
    )

    # 2. WHO GHO AMR & AMC separated
    wa = GOLD / "gold_who_gho_amr.parquet"
    wc = GOLD / "gold_who_gho_amc.parquet"
    wa_n = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{wa.as_posix()}')").fetchone()[0])
    wc_n = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{wc.as_posix()}')").fetchone()[0])
    wa_overlap = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{wa.as_posix()}') "
            "WHERE indicator_code LIKE 'GLASSAMC%'"
        ).fetchone()[0]
    )
    add("who_gho_amr_nonempty", wa_n > 0, wa_n, "WHO GHO AMR indicators present.")
    add("who_gho_amc_nonempty", wc_n > 0, wc_n, "WHO GHO AMC indicators present.")
    add(
        "who_amr_amc_domains_disjoint",
        wa_overlap == 0,
        wa_overlap,
        "No AMC indicators mixed into AMR table.",
    )

    # 3. WHO GLASS-AMU Excel parsed tables
    atc4 = GOLD / "gold_glass_amu_atc4.parquet"
    aware = GOLD / "gold_glass_amu_aware.parquet"
    ctx = GOLD / "gold_glass_amu_context.parquet"
    atc4_n = int(
        con.execute(f"SELECT COUNT(*) FROM read_parquet('{atc4.as_posix()}')").fetchone()[0]
    )
    aware_n = int(
        con.execute(f"SELECT COUNT(*) FROM read_parquet('{aware.as_posix()}')").fetchone()[0]
    )
    ctx_n = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{ctx.as_posix()}')").fetchone()[0])
    add(
        "glass_amu_excel_parsed",
        atc4_n > 50_000 and aware_n > 2_000 and ctx_n > 500,
        {"atc4": atc4_n, "aware": aware_n, "context": ctx_n},
        "Full GLASS-AMU_2016-24_dataset.xlsx sheets parsed into Parquet.",
    )

    # 4. WHO GLASS-AMR portal CSV count sample
    gamr = GOLD / "gold_glass_amr_sample.parquet"
    gamr_n = int(
        con.execute(f"SELECT COUNT(*) FROM read_parquet('{gamr.as_posix()}')").fetchone()[0]
    )
    gamr_bad = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{gamr.as_posix()}') "
            "WHERE tested_count IS NOT NULL AND resistant_count IS NOT NULL AND resistant_count > tested_count"
        ).fetchone()[0]
    )
    add(
        "glass_amr_sample_valid_counts",
        gamr_n > 0 and gamr_bad == 0,
        {"rows": gamr_n, "bad": gamr_bad},
        "resistant_count <= tested_count.",
    )

    # 5. BV-BRC FTPS summary
    bv = GOLD / "gold_bvbrc_amr_summary.parquet"
    bv_n = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{bv.as_posix()}')").fetchone()[0])
    bv_bad = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{bv.as_posix()}') WHERE resistant_n > tested_definitive_n"
        ).fetchone()[0]
    )
    add(
        "bvbrc_summary_valid",
        bv_n > 1000 and bv_bad == 0,
        {"summary_rows": bv_n, "bad": bv_bad},
        "BV-BRC denominators valid.",
    )

    # 6. CARD/ARO reference ontology
    card_slv = SILVER / "card_aro" / "aro_index.parquet"
    card_n = int(
        con.execute(f"SELECT COUNT(*) FROM read_parquet('{card_slv.as_posix()}')").fetchone()[0]
    )
    card_null_acc = int(
        con.execute(
            f"SELECT COUNT(*) FROM read_parquet('{card_slv.as_posix()}') WHERE \"ARO Accession\" IS NULL OR trim(\"ARO Accession\") = ''"
        ).fetchone()[0]
    )
    add(
        "card_aro_non_null_accessions",
        card_n > 5000 and card_null_acc == 0,
        {"rows": card_n, "null_acc": card_null_acc},
        "ARO ontology reference clean.",
    )

    failed = [c["name"] for c in checks if not c["passed"]]
    scorecard = {
        "scorecard_version": "1.2",
        "built_at_utc": datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z"),
        "passed": not failed,
        "checks_passed": len(checks) - len(failed),
        "checks_total": len(checks),
        "failed_checks": failed,
        "summary_counts": {
            "earsnet_gold_rows": en_n,
            "who_gho_amr_rows": wa_n,
            "who_gho_amc_rows": wc_n,
            "glass_amu_atc4_rows": atc4_n,
            "glass_amu_aware_rows": aware_n,
            "glass_amu_context_rows": ctx_n,
            "glass_amr_sample_rows": gamr_n,
            "bvbrc_summary_rows": bv_n,
            "card_aro_entries": card_n,
        },
        "checks": checks,
    }
    out = GOLD / "multisource_dq_scorecard.json"
    out.write_text(json.dumps(scorecard, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(scorecard, indent=2))
    return 0 if scorecard["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
