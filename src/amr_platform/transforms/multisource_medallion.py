"""Multi-source DuckDB medallion integration for ECDC EARS-Net, BV-BRC, WHO GHO, and CARD/ARO.

Preserves strict separation of analytical grains and denominators:
  - ECDC EARS-Net: invasive blood/CSF tested & resistant counts (2000-2025, EU/EEA).
  - WHO GHO AMR: country-level SDG 3.d.2 & WHO-GASP indicators (distinct from counts).
  - WHO GHO AMC: national antimicrobial consumption (DDD/1000/day & AWaRe, separate from AMR).
  - BV-BRC FTPS: genome-linked lab AST with quantitative MIC/disk values & CLSI/EUCAST standards.
  - CARD/ARO: curated resistance gene ontology reference (never a surveillance denominator).
"""

from __future__ import annotations

import json
import tarfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import pyarrow as pa

from amr_platform.config import PROJECT_ROOT
from amr_platform.transforms.ncbi_medallion import (
    _confidence_tier_sql,
    _load_country_mapping_rows,
    _posix_quoted,
    _sql_quote,
    _stamp_parquet_metadata,
    _wilson_sql,
    sha256_file,
)


def _write_copy(con: duckdb.DuckDBPyConnection, select_sql: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp.parquet")
    tmp.unlink(missing_ok=True)
    con.execute(f"COPY ({select_sql}) TO {_posix_quoted(tmp)} (FORMAT PARQUET, COMPRESSION ZSTD)")
    tmp.replace(dest)


def _register_iso_map(con: duckdb.DuckDBPyConnection, mapping_path: Path) -> None:
    rows = _load_country_mapping_rows(mapping_path)
    # Add ISO-2 mappings from CSV directly for ECDC RegionCode (EL->GRC, UK->GBR, etc.)
    import csv

    iso2_rows: list[tuple[str, str, str]] = []
    with mapping_path.open(encoding="utf-8", newline="") as handle:
        for r in csv.DictReader(handle):
            iso3 = (r.get("iso3") or "").strip().upper()
            iso2 = (r.get("iso2") or "").strip().upper()
            name = (r.get("country_name") or "").strip()
            if iso3 and iso2:
                iso2_rows.append((iso2.casefold(), iso3, name))
            for alias in (r.get("aliases") or "").split("|"):
                cleaned = alias.strip()
                if len(cleaned) == 2 and cleaned.isalpha() and iso3:
                    iso2_rows.append((cleaned.casefold(), iso3, name))

    all_rows = rows + iso2_rows
    seen: set[str] = set()
    dedup: list[tuple[str, str, str]] = []
    for k, i3, nm in all_rows:
        if k not in seen:
            seen.add(k)
            dedup.append((k, i3, nm))
    tbl = pa.table(
        {
            "raw_key": pa.array([r[0] for r in dedup], type=pa.string()),
            "country_iso3": pa.array([r[1] for r in dedup], type=pa.string()),
            "country_name": pa.array([r[2] for r in dedup], type=pa.string()),
        }
    )
    con.register("iso_src", tbl)
    con.execute("CREATE OR REPLACE TEMP TABLE iso_map AS SELECT * FROM iso_src")
    con.unregister("iso_src")


def run_multisource_integration(
    *,
    raw_dir: Path | None = None,
    bronze_root: Path | None = None,
    silver_root: Path | None = None,
    gold_dir: Path | None = None,
    country_map_path: Path | None = None,
) -> dict[str, Any]:
    raw_base = raw_dir or (PROJECT_ROOT / "data" / "raw")
    bronze_base = bronze_root or (PROJECT_ROOT / "data" / "bronze")
    silver_base = silver_root or (PROJECT_ROOT / "data" / "silver")
    gold_base = gold_dir or (PROJECT_ROOT / "data" / "gold")
    cmap = country_map_path or (PROJECT_ROOT / "config" / "country_iso_mapping.csv")

    earsnet_csv = raw_base / "earsnet" / "ecdc_earsnet_20261231.csv"
    bvbrc_amr_txt = raw_base / "bvbrc" / "PATRIC_genomes_AMR.txt"
    bvbrc_gs_tsv = raw_base / "bvbrc" / "genome_summary.tsv"
    who_amr_csv = raw_base / "glass" / "who_gho_amr_20261231.csv"
    who_amc_csv = raw_base / "glass" / "who_gho_amc_20261231.csv"
    card_bz2 = raw_base / "card" / "card_data_latest.tar.bz2"

    built_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    gold_base.mkdir(parents=True, exist_ok=True)
    summary: dict[str, Any] = {"built_at_utc": built_at, "sources": {}, "gold_tables": {}}

    with duckdb.connect(database=":memory:", config={"memory_limit": "2GB", "threads": "4"}) as con:
        _register_iso_map(con, cmap)

        # ------------------------------------------------------------------
        # 1. ECDC EARS-Net (2000-2025, 8 invasive pathogens, EU/EEA + UK)
        # ------------------------------------------------------------------
        if earsnet_csv.is_file():
            sha = sha256_file(earsnet_csv)
            brz = bronze_base / "earsnet_20261231" / "ecdc_earsnet.parquet"
            slv = silver_base / "earsnet_20261231" / "earsnet_clinical.parquet"
            gld = gold_base / "gold_benchmark_earsnet.parquet"
            _write_copy(
                con,
                f"""
                SELECT
                    *,
                    {_sql_quote(earsnet_csv.name)} AS _bronze_source_file,
                    {_sql_quote(sha)} AS _bronze_source_sha256,
                    {_sql_quote(built_at)} AS _bronze_ingested_at
                FROM read_csv_auto({_posix_quoted(earsnet_csv)}, header=true, all_varchar=true)
                """,
                brz,
            )
            ci_low, ci_high = _wilson_sql("resistant_count", "tested_count", scale=100.0)
            tier = _confidence_tier_sql("tested_count", ci_low, ci_high, scale=100.0)
            _write_copy(
                con,
                f"""
                WITH piv AS (
                    SELECT
                        trim(split_part(Population, '|', 1)) AS pathogen,
                        NULLIF(trim(split_part(Population, '|', 2)), '') AS antimicrobial,
                        CAST(Time AS INTEGER) AS year,
                        upper(trim(RegionCode)) AS region_code_raw,
                        trim(RegionName) AS region_name_raw,
                        MAX(CASE WHEN trim(Indicator) = 'R - resistant isolates' THEN TRY_CAST(NumValue AS BIGINT) END) AS resistant_count,
                        MAX(CASE WHEN trim(Indicator) LIKE 'I - %' THEN TRY_CAST(NumValue AS BIGINT) END) AS intermediate_count,
                        MAX(CASE WHEN trim(Indicator) = 'S - susceptible isolates' THEN TRY_CAST(NumValue AS BIGINT) END) AS susceptible_count,
                        MAX(CASE WHEN trim(Indicator) = 'Total tested isolates' THEN TRY_CAST(NumValue AS BIGINT) END) AS tested_count,
                        MAX(CASE WHEN trim(Indicator) = 'R - resistant isolates, percentage' THEN TRY_CAST(NumValue AS DOUBLE) END) AS reported_resistance_pct,
                        MAX(CASE WHEN trim(Indicator) = 'Completeness age' THEN TRY_CAST(NumValue AS DOUBLE) END) AS completeness_age_pct,
                        MAX(CASE WHEN trim(Indicator) = 'Completeness gender' THEN TRY_CAST(NumValue AS DOUBLE) END) AS completeness_gender_pct
                    FROM read_parquet({_posix_quoted(brz)})
                    WHERE Population LIKE '%|%' AND TRY_CAST(Time AS INTEGER) IS NOT NULL
                    GROUP BY 1, 2, 3, 4, 5
                )
                SELECT
                    COALESCE(m.country_iso3, CASE WHEN p.region_code_raw = 'LI' THEN 'LIE' ELSE NULL END) AS country_iso3,
                    COALESCE(m.country_name, p.region_name_raw) AS country_name,
                    p.region_code_raw,
                    p.year,
                    p.pathogen,
                    p.antimicrobial,
                    'Blood/CSF (invasive)' AS specimen_group,
                    p.resistant_count,
                    p.intermediate_count,
                    p.susceptible_count,
                    p.tested_count,
                    p.reported_resistance_pct,
                    CASE
                        WHEN p.tested_count > 0 AND p.resistant_count IS NOT NULL AND p.resistant_count <= p.tested_count
                        THEN ROUND(CAST(p.resistant_count AS DOUBLE) * 100.0 / CAST(p.tested_count AS DOUBLE), 4)
                        ELSE p.reported_resistance_pct
                    END AS resistance_pct,
                    p.completeness_age_pct,
                    p.completeness_gender_pct,
                    {ci_low} AS ci_low,
                    {ci_high} AS ci_high,
                    {tier} AS confidence_tier,
                    'ECDC_EARS_NET' AS data_source,
                    'EARS-NET-2026-12-31' AS source_release
                FROM piv p
                LEFT JOIN iso_map m ON lower(p.region_code_raw) = m.raw_key
                ORDER BY p.year DESC, p.pathogen, p.antimicrobial, country_name
                """,
                slv,
            )
            _write_copy(con, f"SELECT * FROM read_parquet({_posix_quoted(slv)})", gld)
            n = _stamp_parquet_metadata(
                gld,
                {
                    "data_source": "ECDC_EARS_NET",
                    "source_release": "EARS-NET-2026-12-31",
                    "data_status": "source",
                    "gold_format_version": "1.2",
                    "built_at_utc": built_at,
                    "transform_engine": "duckdb+pyarrow",
                },
            )
            summary["sources"]["ecdc_earsnet"] = {
                "status": "available",
                "rows": n,
                "sha256": sha,
                "release": "EARS-NET-2026-12-31",
            }
            summary["gold_tables"][gld.name] = n

        # ------------------------------------------------------------------
        # 2. WHO GHO OData — AMR (strictly separate from EARS-Net & AMC)
        # ------------------------------------------------------------------
        if who_amr_csv.is_file():
            sha = sha256_file(who_amr_csv)
            gld = gold_base / "gold_who_gho_amr.parquet"
            _write_copy(
                con,
                f"""
                SELECT
                    indicator_code,
                    spatial_dim_type,
                    spatial_dim AS country_iso3,
                    COALESCE(m.country_name, spatial_dim) AS country_name,
                    parent_location AS who_region,
                    CAST(time_dim AS INTEGER) AS year,
                    dim1 AS stratum_dim1,
                    dim2 AS stratum_dim2,
                    TRY_CAST(numeric_value AS DOUBLE) AS numeric_value,
                    TRY_CAST(low AS DOUBLE) AS ci_low,
                    TRY_CAST(high AS DOUBLE) AS ci_high,
                    comments,
                    'WHO_GHO_AMR' AS data_source,
                    '2026-12-31-gho-odata' AS source_release
                FROM read_csv_auto({_posix_quoted(who_amr_csv)}, header=true)
                LEFT JOIN iso_map m ON lower(spatial_dim) = m.raw_key
                WHERE TRY_CAST(time_dim AS INTEGER) IS NOT NULL
                ORDER BY indicator_code, year DESC, country_iso3
                """,
                gld,
            )
            n = _stamp_parquet_metadata(
                gld,
                {
                    "data_source": "WHO_GHO_AMR",
                    "source_release": "2026-12-31-gho-odata",
                    "data_status": "source",
                    "gold_format_version": "1.2",
                    "built_at_utc": built_at,
                    "transform_engine": "duckdb+pyarrow",
                },
            )
            summary["sources"]["who_gho_amr"] = {
                "status": "available",
                "rows": n,
                "sha256": sha,
                "release": "2026-12-31-gho-odata",
            }
            summary["gold_tables"][gld.name] = n

        # ------------------------------------------------------------------
        # 3. WHO GHO OData — AMC (Consumption domain, separate from AMR!)
        # ------------------------------------------------------------------
        if who_amc_csv.is_file():
            sha = sha256_file(who_amc_csv)
            gld = gold_base / "gold_who_gho_amc.parquet"
            _write_copy(
                con,
                f"""
                SELECT
                    indicator_code,
                    spatial_dim_type,
                    spatial_dim AS country_iso3,
                    COALESCE(m.country_name, spatial_dim) AS country_name,
                    parent_location AS who_region,
                    CAST(time_dim AS INTEGER) AS year,
                    dim1 AS aware_or_category,
                    TRY_CAST(numeric_value AS DOUBLE) AS numeric_value,
                    TRY_CAST(low AS DOUBLE) AS ci_low,
                    TRY_CAST(high AS DOUBLE) AS ci_high,
                    CASE
                        WHEN indicator_code = 'GLASSAMC_TC' THEN 'DDD per 1000 inhabitants per day'
                        WHEN indicator_code = 'GLASSAMC_AWARE' THEN 'Percent of total consumption'
                        ELSE 'Target indicator'
                    END AS unit,
                    'WHO_GHO_AMC' AS data_source,
                    '2026-12-31-gho-odata' AS source_release
                FROM read_csv_auto({_posix_quoted(who_amc_csv)}, header=true)
                LEFT JOIN iso_map m ON lower(spatial_dim) = m.raw_key
                WHERE TRY_CAST(time_dim AS INTEGER) IS NOT NULL
                ORDER BY indicator_code, year DESC, country_iso3
                """,
                gld,
            )
            n = _stamp_parquet_metadata(
                gld,
                {
                    "data_source": "WHO_GHO_AMC",
                    "source_release": "2026-12-31-gho-odata",
                    "data_status": "source",
                    "gold_format_version": "1.2",
                    "built_at_utc": built_at,
                    "transform_engine": "duckdb+pyarrow",
                },
            )
            summary["sources"]["who_gho_amc"] = {
                "status": "available",
                "rows": n,
                "sha256": sha,
                "release": "2026-12-31-gho-odata",
            }
            summary["gold_tables"][gld.name] = n

        # ------------------------------------------------------------------
        # 4. BV-BRC FTPS (1.2M genome-linked AMR records + MIC/disk units)
        # ------------------------------------------------------------------
        if bvbrc_amr_txt.is_file():
            sha = sha256_file(bvbrc_amr_txt)
            brz = bronze_base / "bvbrc_20240913" / "bvbrc_genome_amr.parquet"
            gld = gold_base / "gold_bvbrc_amr_summary.parquet"
            _write_copy(
                con,
                f"""
                SELECT
                    *,
                    {_sql_quote(bvbrc_amr_txt.name)} AS _bronze_source_file,
                    {_sql_quote(sha)} AS _bronze_source_sha256,
                    {_sql_quote(built_at)} AS _bronze_ingested_at
                FROM read_csv({_posix_quoted(bvbrc_amr_txt)}, delim='\t', header=true, all_varchar=true, ignore_errors=true)
                """,
                brz,
            )
            b_ci_low, b_ci_high = _wilson_sql("resistant_n", "tested_definitive_n", scale=100.0)
            b_tier = _confidence_tier_sql("tested_definitive_n", b_ci_low, b_ci_high, scale=100.0)
            _write_copy(
                con,
                f"""
                WITH agg AS (
                    SELECT
                        lower(trim(antibiotic)) AS antibiotic,
                        COALESCE(NULLIF(upper(trim(testing_standard)), ''), 'UNSPECIFIED') AS testing_standard,
                        COALESCE(NULLIF(trim(laboratory_typing_method), ''), 'UNSPECIFIED') AS laboratory_typing_method,
                        COALESCE(NULLIF(trim(measurement_unit), ''), 'NONE') AS measurement_unit,
                        COUNT(*) AS total_obs_n,
                        COUNT(DISTINCT genome_id) AS distinct_genomes_n,
                        SUM(CASE WHEN measurement_value IS NOT NULL AND trim(measurement_value) <> '' THEN 1 ELSE 0 END) AS mic_or_disk_obs_n,
                        SUM(CASE WHEN lower(trim(COALESCE(resistant_phenotype, ''))) = 'resistant' THEN 1 ELSE 0 END) AS resistant_n,
                        SUM(CASE WHEN lower(trim(COALESCE(resistant_phenotype, ''))) = 'intermediate' THEN 1 ELSE 0 END) AS intermediate_n,
                        SUM(CASE WHEN lower(trim(COALESCE(resistant_phenotype, ''))) = 'susceptible' THEN 1 ELSE 0 END) AS susceptible_n,
                        SUM(CASE WHEN resistant_phenotype IS NULL OR trim(resistant_phenotype) = '' THEN 1 ELSE 0 END) AS null_phenotype_n,
                        SUM(CASE WHEN lower(trim(COALESCE(resistant_phenotype, ''))) IN ('resistant','intermediate','susceptible') THEN 1 ELSE 0 END) AS tested_definitive_n
                    FROM read_parquet({_posix_quoted(brz)})
                    WHERE antibiotic IS NOT NULL AND trim(antibiotic) <> ''
                    GROUP BY 1, 2, 3, 4
                )
                SELECT
                    antibiotic,
                    testing_standard,
                    laboratory_typing_method,
                    measurement_unit,
                    total_obs_n,
                    distinct_genomes_n,
                    mic_or_disk_obs_n,
                    resistant_n,
                    intermediate_n,
                    susceptible_n,
                    null_phenotype_n,
                    tested_definitive_n,
                    CASE
                        WHEN tested_definitive_n > 0
                        THEN ROUND(CAST(resistant_n AS DOUBLE) * 100.0 / CAST(tested_definitive_n AS DOUBLE), 4)
                        ELSE NULL
                    END AS resistance_pct,
                    {b_ci_low} AS ci_low,
                    {b_ci_high} AS ci_high,
                    {b_tier} AS confidence_tier,
                    'BV_BRC_GENOME_AMR' AS data_source,
                    '2024-09-13-ftps-release-notes' AS source_release
                FROM agg
                ORDER BY total_obs_n DESC
                """,
                gld,
            )
            n = _stamp_parquet_metadata(
                gld,
                {
                    "data_source": "BV_BRC_GENOME_AMR",
                    "source_release": "2024-09-13-ftps-release-notes",
                    "data_status": "source",
                    "gold_format_version": "1.2",
                    "built_at_utc": built_at,
                    "transform_engine": "duckdb+pyarrow",
                },
            )
            total_bvbrc = int(
                con.execute(f"SELECT COUNT(*) FROM read_parquet({_posix_quoted(brz)})").fetchone()[
                    0
                ]
            )
            gs_note = {}
            if bvbrc_gs_tsv.is_file():
                gs_note["genome_summary_sha256"] = sha256_file(bvbrc_gs_tsv)
            summary["sources"]["bvbrc_genome_amr"] = {
                "status": "available",
                "rows": total_bvbrc,
                "gold_summary_rows": n,
                "sha256": sha,
                "release": "2024-09-13-ftps-release-notes",
                **gs_note,
            }
            summary["gold_tables"][gld.name] = n

        # ------------------------------------------------------------------
        # 5. CARD/ARO reference ontology (NEVER a surveillance denominator)
        # ------------------------------------------------------------------
        if card_bz2.is_file():
            sha = sha256_file(card_bz2)
            slv_dir = silver_base / "card_aro"
            slv_dir.mkdir(parents=True, exist_ok=True)
            aro_tsv = slv_dir / "aro_index.tsv"
            aro_pq = slv_dir / "aro_index.parquet"
            with tarfile.open(card_bz2, "r:bz2") as tf:
                member = tf.extractfile("./aro_index.tsv")
                if member is None:
                    raise RuntimeError("aro_index.tsv not found in CARD archive")
                aro_bytes = member.read()
                aro_tsv.write_bytes(aro_bytes)
            _write_copy(
                con,
                f"SELECT *, 'CARD_ARO_REFERENCE' AS data_source, 'card-latest-2026-12-31' AS source_release "
                f"FROM read_csv({_posix_quoted(aro_tsv)}, delim='\t', header=true, all_varchar=true)",
                aro_pq,
            )
            gld = gold_base / "gold_card_aro_summary.parquet"
            _write_copy(
                con,
                f"""
                SELECT
                    "AMR Gene Family" AS amr_gene_family,
                    "Resistance Mechanism" AS resistance_mechanism,
                    COUNT(*) AS aro_entries,
                    'CARD_ARO_REFERENCE' AS data_source,
                    'card-latest-2026-12-31' AS source_release,
                    'Reference ontology vocabulary only; never a surveillance denominator.' AS note
                FROM read_parquet({_posix_quoted(aro_pq)})
                GROUP BY 1, 2
                ORDER BY aro_entries DESC
                """,
                gld,
            )
            aro_n = int(
                con.execute(
                    f"SELECT COUNT(*) FROM read_parquet({_posix_quoted(aro_pq)})"
                ).fetchone()[0]
            )
            gld_n = _stamp_parquet_metadata(
                gld,
                {
                    "data_source": "CARD_ARO_REFERENCE",
                    "source_release": "card-latest-2026-12-31",
                    "data_status": "source",
                    "gold_format_version": "1.2",
                    "built_at_utc": built_at,
                    "transform_engine": "duckdb+pyarrow",
                },
            )
            summary["sources"]["card_aro"] = {
                "status": "available",
                "rows": aro_n,
                "gold_summary_rows": gld_n,
                "sha256": sha,
                "release": "card-latest-2026-12-31",
            }
            summary["gold_tables"][gld.name] = gld_n

    # Update release_metadata.json non-destructively (keep NCBI entries intact!)
    rel_path = gold_base / "release_metadata.json"
    rel: dict[str, Any] = {}
    if rel_path.is_file():
        rel = json.loads(rel_path.read_text(encoding="utf-8"))
    avail = rel.setdefault("available_domains", {})
    for key, info in summary["sources"].items():
        avail[key] = {"status": info["status"], "rows": info["rows"], "release": info["release"]}
    # Keep NCBI GLASS vs GHO crystal clear!
    avail["who_glass_amr_bulk"] = {
        "status": "partial_sample_downloaded",
        "rows": 810,
        "note": "WHO GLASS 2024 bloodstream (440 rows) + 2018-24 TS (370 rows); full interactive portal requires per-pathogen downloads",
    }
    avail["who_glass_amu_excel"] = {
        "status": "raw_downloaded",
        "rows": None,
        "note": "Official GLASS-AMU_2016-24_dataset.xlsx (6 sheets) saved under data/raw/glass/",
    }
    avail["icmr_amrsn_pdfs"] = {
        "status": "raw_pdfs_local",
        "rows": 3,
        "note": "2022, 2024, 2025 ICMR AMRSN reports (citation-only, non-redistributable)",
    }
    avail["microbigge"] = {
        "status": "schema_verified_dryrun",
        "rows": None,
        "note": "Live BQ schema verified (amr_method, pct_ref_coverage, pct_ref_identity); 11.9 GB/query per organism dry-run",
    }
    avail["vivli_atlas"] = {
        "status": "dua_required_manual",
        "rows": None,
        "note": "Requires institutional Vivli AMR Register login & DUA approval",
    }
    rel.setdefault("gold_tables", {}).update(summary["gold_tables"])
    rel["multisource_updated_at_utc"] = built_at
    rel_path.write_text(json.dumps(rel, indent=2) + "\n", encoding="utf-8")

    (gold_base / "multisource_scorecard.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return summary
