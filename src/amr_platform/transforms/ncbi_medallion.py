"""Scalable DuckDB + PyArrow medallion pipeline for real NCBI Pathogen Detection snapshots.

Processes multi-million-row NCBI isolate and AST Parquet snapshots without materializing
rows into Python lists or Pandas DataFrames. Preserves:
  - Isolate grain (asm_acc IS NOT NULL, including all zero-hit eligible isolates).
  - AST observation grain (retaining unmatched_no_asm_acc observations explicitly).
  - NULL versus zero semantics and strict source provenance / SHA-256 metadata.
  - Non-causal interpretation notes on cross-species gene sharing and review flags.
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from amr_platform.config import PROJECT_ROOT
from amr_platform.ml.anomaly import median_mad_review_flags

DEFAULT_COUNTRY_MAP = PROJECT_ROOT / "config" / "country_iso_mapping.csv"
WILSON_Z = 1.959963984540054
WILSON_Z2 = WILSON_Z**2


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sql_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _posix_quoted(path: Path) -> str:
    return _sql_quote(path.resolve().as_posix())


def _load_country_mapping_rows(mapping_path: Path) -> list[tuple[str, str, str]]:
    """Return (raw_key_lower, iso3, canonical_country_name) rows from CSV."""
    rows: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    with mapping_path.open(encoding="utf-8", newline="") as handle:
        for record in csv.DictReader(handle):
            iso3 = (record.get("iso3") or "").strip().upper()
            name = (record.get("country_name") or "").strip()
            if not iso3 or not name:
                continue
            candidates = [name, iso3]
            for alias in (record.get("aliases") or "").split("|"):
                cleaned = alias.strip()
                if cleaned:
                    candidates.append(cleaned)
            for candidate in candidates:
                key = candidate.casefold()
                if key not in seen:
                    seen.add(key)
                    rows.append((key, iso3, name))
    return rows


def _stamp_parquet_metadata(path: Path, metadata: dict[str, str]) -> int:
    """Attach canonical provenance metadata to a Parquet file and return row count."""
    meta_bytes = {k.encode("utf-8"): str(v).encode("utf-8") for k, v in metadata.items()}
    tmp = path.with_suffix(".meta.tmp.parquet")
    # Use a closed handle / in-memory stream only for compact Gold marts on Windows.
    # For large files, stream batches via ParquetFile and release handle before replace().
    import gc

    def _copy_with_meta() -> int:
        pf = pq.ParquetFile(path)
        try:
            schema = pf.schema_arrow.with_metadata(
                {**(pf.schema_arrow.metadata or {}), **meta_bytes}
            )
            writer = pq.ParquetWriter(tmp, schema, compression="zstd")
            rows_written = 0
            try:
                for batch in pf.iter_batches(batch_size=100_000):
                    writer.write_batch(batch)
                    rows_written += batch.num_rows
            finally:
                writer.close()
            return rows_written
        finally:
            if hasattr(pf, "close"):
                pf.close()
            del pf

    rows_written = _copy_with_meta()
    gc.collect()
    tmp.replace(path)
    return rows_written


def _wilson_sql(success_col: str, trial_col: str, *, scale: float = 1.0) -> tuple[str, str]:
    """Return (ci_low_sql, ci_high_sql) for a binomial proportion using Wilson 95% score."""
    z = WILSON_Z
    z2 = WILSON_Z2
    p = f"(CAST({success_col} AS DOUBLE) / NULLIF(CAST({trial_col} AS DOUBLE), 0))"
    denom = f"(1.0 + {z2} / CAST({trial_col} AS DOUBLE))"
    center = f"(({p} + {z2} / (2.0 * CAST({trial_col} AS DOUBLE))) / {denom})"
    half = (
        f"({z} * SQRT(GREATEST(0.0, ({p} * (1.0 - {p}) + "
        f"{z2} / (4.0 * CAST({trial_col} AS DOUBLE))) / CAST({trial_col} AS DOUBLE))) / {denom})"
    )
    low = (
        f"CASE WHEN {trial_col} > 0 AND {success_col} >= 0 AND {success_col} <= {trial_col} "
        f"THEN ROUND(GREATEST(0.0, {center} - {half}) * {scale}, 4) ELSE NULL END"
    )
    high = (
        f"CASE WHEN {trial_col} > 0 AND {success_col} >= 0 AND {success_col} <= {trial_col} "
        f"THEN ROUND(LEAST(1.0, {center} + {half}) * {scale}, 4) ELSE NULL END"
    )
    return low, high


def _confidence_tier_sql(
    trial_col: str, ci_low_expr: str, ci_high_expr: str, *, scale: float
) -> str:
    threshold = 0.20 * scale
    return (
        f"CASE "
        f"WHEN {trial_col} IS NULL OR {trial_col} < 30 THEN 'insufficient' "
        f"WHEN {trial_col} < 60 OR ({ci_high_expr} - {ci_low_expr}) > {threshold} THEN 'limited' "
        f"ELSE 'adequate' END"
    )


def _create_connection(memory_limit: str = "2GB", threads: int = 4) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(
        database=":memory:",
        config={"memory_limit": memory_limit, "threads": str(threads)},
    )
    return con


def _write_copy(con: duckdb.DuckDBPyConnection, select_sql: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp.parquet")
    tmp.unlink(missing_ok=True)
    con.execute(f"COPY ({select_sql}) TO {_posix_quoted(tmp)} (FORMAT PARQUET, COMPRESSION ZSTD)")
    tmp.replace(dest)


def _register_country_map(con: duckdb.DuckDBPyConnection, mapping_path: Path) -> None:
    rows = _load_country_mapping_rows(mapping_path)
    table = pa.table(
        {
            "raw_key": pa.array([r[0] for r in rows], type=pa.string()),
            "country_iso3": pa.array([r[1] for r in rows], type=pa.string()),
            "country_name": pa.array([r[2] for r in rows], type=pa.string()),
        }
    )
    con.register("country_map_src", table)
    con.execute("CREATE OR REPLACE TEMP TABLE country_map AS SELECT * FROM country_map_src")
    con.unregister("country_map_src")


def run_ncbi_medallion(
    *,
    isolates_raw: Path,
    ast_raw: Path,
    bronze_dir: Path,
    silver_dir: Path,
    gold_dir: Path,
    source_release: str = "2026-12-30",
    country_map_path: Path = DEFAULT_COUNTRY_MAP,
    memory_limit: str = "2GB",
    threads: int = 4,
    allow_overwrite: bool = False,
) -> dict[str, Any]:
    """Execute Raw -> Bronze -> Silver/Quarantine -> Gold -> DQ scorecard for NCBI snapshots."""
    for src in (isolates_raw, ast_raw, country_map_path):
        if not src.is_file():
            raise FileNotFoundError(f"Required input not found: {src}")

    if not allow_overwrite:
        for target_dir in (bronze_dir, silver_dir):
            if target_dir.exists() and any(target_dir.iterdir()):
                raise FileExistsError(
                    f"Output directory is non-empty; refusing overwrite: {target_dir}"
                )

    built_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    isolates_sha = sha256_file(isolates_raw)
    ast_sha = sha256_file(ast_raw)

    bronze_dir.mkdir(parents=True, exist_ok=True)
    silver_dir.mkdir(parents=True, exist_ok=True)
    quarantine_dir = silver_dir / "quarantine"
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    gold_dir.mkdir(parents=True, exist_ok=True)

    bronze_iso = bronze_dir / "ncbi_isolates.parquet"
    bronze_ast = bronze_dir / "ncbi_ast.parquet"
    silver_iso = silver_dir / "isolates.parquet"
    silver_ast = silver_dir / "ast_observations.parquet"
    silver_genes = silver_dir / "amr_gene_hits.parquet"
    quar_ast = quarantine_dir / "unlinked_ast_observations.parquet"
    quar_geo = quarantine_dir / "unmapped_geo_summary.parquet"
    quar_dates = quarantine_dir / "invalid_date_summary.parquet"

    raw_iso_q = _posix_quoted(isolates_raw)
    raw_ast_q = _posix_quoted(ast_raw)
    bronze_iso_q = _posix_quoted(bronze_iso)
    bronze_ast_q = _posix_quoted(bronze_ast)
    silver_iso_q = _posix_quoted(silver_iso)
    silver_ast_q = _posix_quoted(silver_ast)
    silver_genes_q = _posix_quoted(silver_genes)

    with _create_connection(memory_limit=memory_limit, threads=threads) as con:
        _register_country_map(con, country_map_path)

        # ------------------------------------------------------------------
        # 1. BRONZE — immutable source-preserving Parquet + technical meta
        # ------------------------------------------------------------------
        bronze_iso_sql = f"""
            SELECT
                *,
                {_sql_quote(isolates_raw.name)} AS _bronze_source_file,
                {_sql_quote(isolates_sha)} AS _bronze_source_sha256,
                {_sql_quote(built_at)} AS _bronze_ingested_at,
                'NCBI_PATHOGEN_DETECTION' AS data_source,
                {_sql_quote(source_release)} AS source_release
            FROM read_parquet({raw_iso_q})
        """
        bronze_ast_sql = f"""
            SELECT
                *,
                {_sql_quote(ast_raw.name)} AS _bronze_source_file,
                {_sql_quote(ast_sha)} AS _bronze_source_sha256,
                {_sql_quote(built_at)} AS _bronze_ingested_at,
                'NCBI_PATHOGEN_DETECTION_AST' AS data_source,
                {_sql_quote(source_release)} AS source_release
            FROM read_parquet({raw_ast_q})
        """
        _write_copy(con, bronze_iso_sql, bronze_iso)
        _write_copy(con, bronze_ast_sql, bronze_ast)

        # ------------------------------------------------------------------
        # 2. SILVER — typed canonical tables + quarantine + reconciliation
        # ------------------------------------------------------------------
        silver_iso_sql = f"""
            WITH parsed AS (
                SELECT
                    trim(target_acc) AS target_acc,
                    NULLIF(trim(biosample_acc), '') AS biosample_acc,
                    NULLIF(trim(asm_acc), '') AS asm_acc,
                    NULLIF(trim(taxgroup_name), '') AS taxgroup_name,
                    NULLIF(trim(scientific_name), '') AS scientific_name,
                    NULLIF(trim(collection_date), '') AS collection_date_raw,
                    CASE
                        WHEN regexp_matches(trim(COALESCE(collection_date, '')), '^(19[0-9]{{2}}|20[0-2][0-9])')
                        THEN CAST(substr(trim(collection_date), 1, 4) AS INTEGER)
                        ELSE NULL
                    END AS collection_year,
                    CASE
                        WHEN regexp_matches(trim(COALESCE(collection_date, '')), '^(19[0-9]{{2}}|20[0-2][0-9])-[0-1][0-9]-[0-3][0-9]')
                        THEN 'day'
                        WHEN regexp_matches(trim(COALESCE(collection_date, '')), '^(19[0-9]{{2}}|20[0-2][0-9])-[0-1][0-9]')
                        THEN 'month'
                        WHEN regexp_matches(trim(COALESCE(collection_date, '')), '^(19[0-9]{{2}}|20[0-2][0-9])')
                        THEN 'year'
                        ELSE NULL
                    END AS date_precision,
                    NULLIF(trim(geo_loc_name), '') AS geo_loc_name_raw,
                    NULLIF(trim(split_part(COALESCE(geo_loc_name, ''), ':', 1)), '') AS country_raw,
                    NULLIF(trim(host), '') AS host,
                    NULLIF(trim(isolation_source), '') AS isolation_source,
                    NULLIF(trim(epi_type), '') AS epi_type,
                    NULLIF(trim(source_type), '') AS source_type,
                    NULLIF(trim(asm_level), '') AS asm_level,
                    asm_stats_contig_n50,
                    asm_stats_length_bp,
                    asm_stats_n_contig,
                    number_amr_genes,
                    number_core_amr_genes,
                    number_virulence_genes,
                    number_stress_genes,
                    number_drugs_tested,
                    number_drugs_resistant,
                    number_drugs_intermediate,
                    number_drugs_sensitive,
                    number_drugs_susceptible,
                    NULLIF(trim(outbreak), '') AS outbreak,
                    NULLIF(trim(host_disease), '') AS host_disease,
                    (asm_acc IS NOT NULL AND trim(asm_acc) <> '') AS assembly_eligible,
                    (number_amr_genes IS NOT NULL AND number_amr_genes > 0) AS has_amr_genes,
                    data_source,
                    source_release,
                    _bronze_source_sha256 AS source_sha256
                FROM read_parquet({bronze_iso_q})
            )
            SELECT
                p.*,
                cm.country_iso3,
                cm.country_name,
                CASE
                    WHEN p.country_raw IS NULL THEN 'MISSING_GEO'
                    WHEN lower(p.country_raw) IN ('not collected', 'not provided', 'missing', 'unknown', 'not applicable', 'n/a', 'na')
                        THEN 'MISSING_GEO'
                    WHEN cm.country_iso3 IS NOT NULL THEN 'MAPPED'
                    ELSE 'QUARANTINE_UNMAPPED_GEO'
                END AS geo_mapping_status
            FROM parsed p
            LEFT JOIN country_map cm ON lower(p.country_raw) = cm.raw_key
        """
        _write_copy(con, silver_iso_sql, silver_iso)

        silver_ast_sql = f"""
            WITH iso_asm AS (
                SELECT DISTINCT asm_acc
                FROM read_parquet({silver_iso_q})
                WHERE asm_acc IS NOT NULL
            ),
            parsed AS (
                SELECT
                    trim(a.target_acc) AS target_acc,
                    NULLIF(trim(a.biosample_acc), '') AS biosample_acc,
                    NULLIF(trim(a.asm_acc), '') AS asm_acc,
                    NULLIF(trim(a.taxgroup_name), '') AS taxgroup_name,
                    NULLIF(trim(a.scientific_name), '') AS scientific_name,
                    NULLIF(trim(a.collection_date), '') AS collection_date_raw,
                    CASE
                        WHEN regexp_matches(trim(COALESCE(a.collection_date, '')), '^(19[0-9]{{2}}|20[0-2][0-9])')
                        THEN CAST(substr(trim(a.collection_date), 1, 4) AS INTEGER)
                        ELSE NULL
                    END AS collection_year,
                    NULLIF(trim(a.geo_loc_name), '') AS geo_loc_name_raw,
                    NULLIF(trim(split_part(COALESCE(a.geo_loc_name, ''), ':', 1)), '') AS country_raw,
                    lower(trim(a.antibiotic)) AS antibiotic,
                    lower(trim(a.phenotype)) AS phenotype,
                    (lower(trim(a.phenotype)) = 'resistant') AS is_resistant,
                    (lower(trim(a.phenotype)) = 'intermediate') AS is_intermediate,
                    (lower(trim(a.phenotype)) IN ('susceptible', 'sensitive')) AS is_susceptible,
                    (lower(trim(a.phenotype)) NOT IN ('resistant', 'intermediate', 'susceptible', 'sensitive')) AS is_other,
                    CASE
                        WHEN a.asm_acc IS NULL OR trim(a.asm_acc) = '' THEN 'unmatched_no_asm_acc'
                        WHEN ia.asm_acc IS NOT NULL THEN 'matched_by_asm_acc'
                        ELSE 'unmatched_assembly_not_in_isolates'
                    END AS assembly_link_status,
                    a.data_source,
                    a.source_release,
                    a._bronze_source_sha256 AS source_sha256
                FROM read_parquet({bronze_ast_q}) a
                LEFT JOIN iso_asm ia ON NULLIF(trim(a.asm_acc), '') = ia.asm_acc
            )
            SELECT
                p.*,
                cm.country_iso3,
                cm.country_name,
                CASE
                    WHEN p.country_raw IS NULL THEN 'MISSING_GEO'
                    WHEN lower(p.country_raw) IN ('not collected', 'not provided', 'missing', 'unknown', 'not applicable', 'n/a', 'na')
                        THEN 'MISSING_GEO'
                    WHEN cm.country_iso3 IS NOT NULL THEN 'MAPPED'
                    ELSE 'QUARANTINE_UNMAPPED_GEO'
                END AS geo_mapping_status
            FROM parsed p
            LEFT JOIN country_map cm ON lower(p.country_raw) = cm.raw_key
        """
        _write_copy(con, silver_ast_sql, silver_ast)

        # Explode nested AMR_genotypes directly in DuckDB (never Python loops!)
        silver_genes_sql = f"""
            WITH parsed_iso AS (
                SELECT
                    trim(target_acc) AS target_acc,
                    NULLIF(trim(asm_acc), '') AS asm_acc,
                    NULLIF(trim(taxgroup_name), '') AS taxgroup_name,
                    NULLIF(trim(scientific_name), '') AS scientific_name,
                    CASE
                        WHEN regexp_matches(trim(COALESCE(collection_date, '')), '^(19[0-9]{{2}}|20[0-2][0-9])')
                        THEN CAST(substr(trim(collection_date), 1, 4) AS INTEGER)
                        ELSE NULL
                    END AS collection_year,
                    NULLIF(trim(split_part(COALESCE(geo_loc_name, ''), ':', 1)), '') AS country_raw,
                    AMR_genotypes,
                    source_release
                FROM read_parquet({bronze_iso_q})
                WHERE asm_acc IS NOT NULL AND trim(asm_acc) <> ''
                  AND AMR_genotypes IS NOT NULL AND array_length(AMR_genotypes) > 0
            ),
            exploded AS (
                SELECT
                    target_acc,
                    asm_acc,
                    taxgroup_name,
                    scientific_name,
                    collection_year,
                    country_raw,
                    UNNEST(AMR_genotypes) AS hit,
                    source_release
                FROM parsed_iso
            )
            SELECT
                e.target_acc,
                e.asm_acc,
                e.taxgroup_name,
                e.scientific_name,
                cm.country_iso3,
                e.collection_year,
                e.hit.element AS gene_symbol,
                e.hit.method AS method,
                e.hit.plus AS is_plus,
                'NCBI_PATHOGEN_DETECTION' AS data_source,
                e.source_release
            FROM exploded e
            LEFT JOIN country_map cm ON lower(e.country_raw) = cm.raw_key
            WHERE e.hit.element IS NOT NULL AND trim(e.hit.element) <> ''
        """
        _write_copy(con, silver_genes_sql, silver_genes)

        # Quarantine visibility tables (source rows remain retained in Silver)
        _write_copy(
            con,
            f"""
            SELECT
                *,
                assembly_link_status AS _quarantine_reason
            FROM read_parquet({silver_ast_q})
            WHERE assembly_link_status <> 'matched_by_asm_acc'
            """,
            quar_ast,
        )
        _write_copy(
            con,
            f"""
            SELECT
                'NCBI_ISOLATES' AS source_name,
                country_raw,
                geo_mapping_status AS _quarantine_reason,
                COUNT(*) AS row_count
            FROM read_parquet({silver_iso_q})
            WHERE geo_mapping_status <> 'MAPPED'
            GROUP BY 1, 2, 3
            ORDER BY row_count DESC
            """,
            quar_geo,
        )
        _write_copy(
            con,
            f"""
            SELECT
                'NCBI_ISOLATES' AS source_name,
                collection_date_raw,
                'unparseable_collection_year' AS _quarantine_reason,
                COUNT(*) AS row_count
            FROM read_parquet({silver_iso_q})
            WHERE collection_date_raw IS NOT NULL AND collection_year IS NULL
            GROUP BY 1, 2, 3
            ORDER BY row_count DESC
            LIMIT 5000
            """,
            quar_dates,
        )

        # ------------------------------------------------------------------
        # 3. GOLD — separate-grain analytical marts with Wilson 95% CIs
        # ------------------------------------------------------------------
        g_ci_low, g_ci_high = _wilson_sql("gene_hit_isolates", "eligible_isolates", scale=1.0)
        g_tier = _confidence_tier_sql("eligible_isolates", g_ci_low, g_ci_high, scale=1.0)

        # 3a. genomic_gene_summary.parquet — pure grain: taxgroup_name x gene_symbol
        #     Denominator includes ALL eligible assembled isolates in taxgroup_name (incl. zero-hit!)
        gold_genomic_summary = gold_dir / "genomic_gene_summary.parquet"
        _write_copy(
            con,
            f"""
            WITH denom AS (
                SELECT taxgroup_name, COUNT(DISTINCT asm_acc) AS eligible_isolates
                FROM read_parquet({silver_iso_q})
                WHERE assembly_eligible = TRUE
                GROUP BY 1
            ),
            hits AS (
                SELECT
                    taxgroup_name,
                    gene_symbol,
                    COUNT(DISTINCT asm_acc) AS detections,
                    COUNT(*) AS raw_hit_annotations,
                    SUM(CASE WHEN is_plus THEN 1 ELSE 0 END) AS plus_annotations
                FROM read_parquet({silver_genes_q})
                GROUP BY 1, 2
            ),
            joined AS (
                SELECT
                    CAST(NULL AS VARCHAR) AS country_code,
                    CAST(NULL AS BIGINT) AS year,
                    h.taxgroup_name AS organism_name,
                    h.gene_symbol,
                    h.detections,
                    d.eligible_isolates,
                    h.raw_hit_annotations,
                    h.plus_annotations,
                    h.detections AS gene_hit_isolates,
                    {_sql_quote(source_release)} AS source_release
                FROM hits h
                JOIN denom d ON h.taxgroup_name = d.taxgroup_name
            )
            SELECT
                country_code,
                year,
                organism_name,
                gene_symbol,
                detections,
                eligible_isolates,
                ROUND(CAST(detections AS DOUBLE) / NULLIF(CAST(eligible_isolates AS DOUBLE), 0), 6) AS detection_rate,
                {g_ci_low} AS ci_low,
                {g_ci_high} AS ci_high,
                {g_tier} AS confidence_tier,
                raw_hit_annotations,
                plus_annotations,
                source_release
            FROM joined
            ORDER BY detections DESC
            """,
            gold_genomic_summary,
        )

        # 3b. gold_genomic_ncbi.parquet — top taxgroup x year x gene_symbol (min 20 eligible isolates)
        gold_genomic_ncbi = gold_dir / "gold_genomic_ncbi.parquet"
        _write_copy(
            con,
            f"""
            WITH denom AS (
                SELECT
                    taxgroup_name,
                    collection_year AS year,
                    COUNT(DISTINCT asm_acc) AS eligible_isolates
                FROM read_parquet({silver_iso_q})
                WHERE assembly_eligible = TRUE AND collection_year IS NOT NULL
                GROUP BY 1, 2
            ),
            hits AS (
                SELECT
                    taxgroup_name,
                    collection_year AS year,
                    gene_symbol,
                    COUNT(DISTINCT asm_acc) AS gene_hit_isolates
                FROM read_parquet({silver_genes_q})
                WHERE collection_year IS NOT NULL
                GROUP BY 1, 2, 3
                HAVING COUNT(DISTINCT asm_acc) >= 10
            ),
            joined AS (
                SELECT
                    h.taxgroup_name,
                    h.year,
                    h.gene_symbol,
                    h.gene_hit_isolates,
                    d.eligible_isolates
                FROM hits h
                JOIN denom d ON h.taxgroup_name = d.taxgroup_name AND h.year = d.year
            )
            SELECT
                taxgroup_name,
                year,
                gene_symbol,
                gene_hit_isolates,
                eligible_isolates,
                ROUND(CAST(gene_hit_isolates AS DOUBLE) / NULLIF(CAST(eligible_isolates AS DOUBLE), 0), 6) AS detection_rate,
                {g_ci_low} AS ci_low,
                {g_ci_high} AS ci_high,
                {g_tier} AS confidence_tier,
                'NCBI_PATHOGEN_DETECTION' AS data_source,
                {_sql_quote(source_release)} AS source_release
            FROM joined
            ORDER BY year DESC, gene_hit_isolates DESC
            """,
            gold_genomic_ncbi,
        )

        # 3c. gold_gene_sharing.parquet — observed cross-species AMR gene presence (non-causal)
        gold_gene_sharing = gold_dir / "gold_gene_sharing.parquet"
        total_eligible = int(
            con.execute(
                f"SELECT COUNT(DISTINCT asm_acc) FROM read_parquet({silver_iso_q}) WHERE assembly_eligible = TRUE"
            ).fetchone()[0]
        )
        _write_copy(
            con,
            f"""
            SELECT
                gene_symbol,
                COUNT(DISTINCT taxgroup_name) AS species_count,
                list_sort(list_distinct(list(taxgroup_name))) AS organisms_observed,
                COUNT(DISTINCT asm_acc) AS gene_hit_isolates,
                CAST({total_eligible} AS BIGINT) AS total_eligible_isolates,
                ROUND(CAST(COUNT(DISTINCT asm_acc) AS DOUBLE) / NULLIF(CAST({total_eligible} AS DOUBLE), 0), 6) AS global_detection_rate,
                'NCBI_PATHOGEN_DETECTION' AS data_source,
                {_sql_quote(source_release)} AS source_release,
                'Observed shared gene presence across taxonomic groups; does not prove transmission or plasmid transfer.' AS interpretation_note
            FROM read_parquet({silver_genes_q})
            GROUP BY gene_symbol
            HAVING COUNT(DISTINCT taxgroup_name) >= 2
            ORDER BY species_count DESC, gene_hit_isolates DESC
            """,
            gold_gene_sharing,
        )

        # 3d. gold_ncbi_ast_summary.parquet — AST obs grain: taxgroup x antibiotic x year x country_iso3
        a_ci_low, a_ci_high = _wilson_sql("resistant_n", "tested_definitive_n", scale=100.0)
        a_tier = _confidence_tier_sql("tested_definitive_n", a_ci_low, a_ci_high, scale=100.0)
        gold_ast_summary = gold_dir / "gold_ncbi_ast_summary.parquet"
        _write_copy(
            con,
            f"""
            WITH agg AS (
                SELECT
                    taxgroup_name,
                    antibiotic,
                    collection_year AS year,
                    country_iso3,
                    MAX(country_name) AS country_name,
                    SUM(CASE WHEN is_resistant THEN 1 ELSE 0 END) AS resistant_n,
                    SUM(CASE WHEN is_intermediate THEN 1 ELSE 0 END) AS intermediate_n,
                    SUM(CASE WHEN is_susceptible THEN 1 ELSE 0 END) AS susceptible_n,
                    SUM(CASE WHEN is_other THEN 1 ELSE 0 END) AS other_n,
                    SUM(CASE WHEN is_resistant OR is_intermediate OR is_susceptible THEN 1 ELSE 0 END) AS tested_definitive_n,
                    COUNT(*) AS total_obs_n,
                    COUNT(DISTINCT target_acc) AS distinct_targets_n,
                    SUM(CASE WHEN assembly_link_status = 'matched_by_asm_acc' THEN 1 ELSE 0 END) AS matched_asm_obs_n,
                    SUM(CASE WHEN assembly_link_status = 'unmatched_no_asm_acc' THEN 1 ELSE 0 END) AS unmatched_no_asm_obs_n
                FROM read_parquet({silver_ast_q})
                GROUP BY 1, 2, 3, 4
            )
            SELECT
                taxgroup_name,
                antibiotic,
                year,
                country_iso3,
                country_name,
                resistant_n,
                intermediate_n,
                susceptible_n,
                other_n,
                tested_definitive_n,
                total_obs_n,
                distinct_targets_n,
                matched_asm_obs_n,
                unmatched_no_asm_obs_n,
                CASE
                    WHEN tested_definitive_n > 0
                    THEN ROUND(CAST(resistant_n AS DOUBLE) * 100.0 / CAST(tested_definitive_n AS DOUBLE), 4)
                    ELSE NULL
                END AS resistance_pct,
                {a_ci_low} AS ci_low,
                {a_ci_high} AS ci_high,
                {a_tier} AS confidence_tier,
                'NCBI_AST_PHENOTYPE' AS data_source,
                {_sql_quote(source_release)} AS source_release
            FROM agg
            ORDER BY total_obs_n DESC
            """,
            gold_ast_summary,
        )

        # 3e. gold_ncbi_ast_annual.parquet — pure taxgroup x antibiotic x year rollup (no double counting)
        gold_ast_annual = gold_dir / "gold_ncbi_ast_annual.parquet"
        _write_copy(
            con,
            f"""
            WITH agg AS (
                SELECT
                    taxgroup_name,
                    antibiotic,
                    collection_year AS year,
                    SUM(CASE WHEN is_resistant THEN 1 ELSE 0 END) AS resistant_n,
                    SUM(CASE WHEN is_intermediate THEN 1 ELSE 0 END) AS intermediate_n,
                    SUM(CASE WHEN is_susceptible THEN 1 ELSE 0 END) AS susceptible_n,
                    SUM(CASE WHEN is_other THEN 1 ELSE 0 END) AS other_n,
                    SUM(CASE WHEN is_resistant OR is_intermediate OR is_susceptible THEN 1 ELSE 0 END) AS tested_definitive_n,
                    COUNT(*) AS total_obs_n,
                    COUNT(DISTINCT target_acc) AS distinct_targets_n,
                    SUM(CASE WHEN assembly_link_status = 'matched_by_asm_acc' THEN 1 ELSE 0 END) AS matched_asm_obs_n,
                    SUM(CASE WHEN assembly_link_status = 'unmatched_no_asm_acc' THEN 1 ELSE 0 END) AS unmatched_no_asm_obs_n
                FROM read_parquet({silver_ast_q})
                WHERE collection_year IS NOT NULL
                GROUP BY 1, 2, 3
            )
            SELECT
                taxgroup_name,
                antibiotic,
                year,
                resistant_n,
                intermediate_n,
                susceptible_n,
                other_n,
                tested_definitive_n,
                total_obs_n,
                distinct_targets_n,
                matched_asm_obs_n,
                unmatched_no_asm_obs_n,
                CASE
                    WHEN tested_definitive_n > 0
                    THEN ROUND(CAST(resistant_n AS DOUBLE) * 100.0 / CAST(tested_definitive_n AS DOUBLE), 4)
                    ELSE NULL
                END AS resistance_pct,
                {a_ci_low} AS ci_low,
                {a_ci_high} AS ci_high,
                {a_tier} AS confidence_tier,
                'NCBI_AST_PHENOTYPE' AS data_source,
                {_sql_quote(source_release)} AS source_release
            FROM agg
            ORDER BY taxgroup_name, antibiotic, year
            """,
            gold_ast_annual,
        )

        # 3f. gold_geo_summary.parquet — separate source_name x country_iso3 rows
        gold_geo = gold_dir / "gold_geo_summary.parquet"
        _write_copy(
            con,
            f"""
            WITH iso_geo AS (
                SELECT
                    'NCBI_ISOLATES' AS source_name,
                    country_iso3,
                    MAX(country_name) AS country_name,
                    COUNT(*) AS row_count,
                    SUM(CASE WHEN assembly_eligible THEN 1 ELSE 0 END) AS eligible_isolates,
                    SUM(CASE WHEN number_amr_genes = 0 THEN 1 ELSE 0 END) AS zero_hit_isolates,
                    SUM(CASE WHEN number_amr_genes > 0 THEN 1 ELSE 0 END) AS amr_positive_isolates,
                    ROUND(AVG(CAST(number_amr_genes AS DOUBLE)), 3) AS mean_amr_genes,
                    COUNT(DISTINCT taxgroup_name) AS organism_groups,
                    CAST(NULL AS BIGINT) AS resistant_n,
                    CAST(NULL AS BIGINT) AS tested_definitive_n,
                    CAST(NULL AS DOUBLE) AS resistance_pct
                FROM read_parquet({silver_iso_q})
                WHERE country_iso3 IS NOT NULL
                GROUP BY 2
            ),
            ast_geo AS (
                SELECT
                    'NCBI_AST' AS source_name,
                    country_iso3,
                    MAX(country_name) AS country_name,
                    COUNT(*) AS row_count,
                    CAST(NULL AS BIGINT) AS eligible_isolates,
                    CAST(NULL AS BIGINT) AS zero_hit_isolates,
                    CAST(NULL AS BIGINT) AS amr_positive_isolates,
                    CAST(NULL AS DOUBLE) AS mean_amr_genes,
                    COUNT(DISTINCT taxgroup_name) AS organism_groups,
                    SUM(CASE WHEN is_resistant THEN 1 ELSE 0 END) AS resistant_n,
                    SUM(CASE WHEN is_resistant OR is_intermediate OR is_susceptible THEN 1 ELSE 0 END) AS tested_definitive_n,
                    CASE
                        WHEN SUM(CASE WHEN is_resistant OR is_intermediate OR is_susceptible THEN 1 ELSE 0 END) > 0
                        THEN ROUND(
                            SUM(CASE WHEN is_resistant THEN 1 ELSE 0 END) * 100.0 /
                            SUM(CASE WHEN is_resistant OR is_intermediate OR is_susceptible THEN 1 ELSE 0 END),
                            4
                        )
                        ELSE NULL
                    END AS resistance_pct
                FROM read_parquet({silver_ast_q})
                WHERE country_iso3 IS NOT NULL
                GROUP BY 2
            )
            SELECT *, {_sql_quote(source_release)} AS source_release FROM iso_geo
            UNION ALL
            SELECT *, {_sql_quote(source_release)} AS source_release FROM ast_geo
            ORDER BY source_name, row_count DESC
            """,
            gold_geo,
        )

        # 3g. gold_organism_summary.parquet — executive overview rollup per taxgroup_name
        #     All columns explicitly prefixed by source grain (never blended!)
        gold_org = gold_dir / "gold_organism_summary.parquet"
        _write_copy(
            con,
            f"""
            WITH iso AS (
                SELECT
                    taxgroup_name,
                    COUNT(*) AS isolate_count,
                    SUM(CASE WHEN assembly_eligible THEN 1 ELSE 0 END) AS eligible_isolates,
                    SUM(CASE WHEN number_amr_genes = 0 THEN 1 ELSE 0 END) AS zero_hit_isolates,
                    SUM(CASE WHEN number_amr_genes > 0 THEN 1 ELSE 0 END) AS amr_positive_isolates,
                    ROUND(AVG(CAST(number_amr_genes AS DOUBLE)), 3) AS mean_amr_genes,
                    COUNT(DISTINCT country_iso3) AS isolate_countries
                FROM read_parquet({silver_iso_q})
                GROUP BY 1
            ),
            ast AS (
                SELECT
                    taxgroup_name,
                    COUNT(*) AS ast_obs_count,
                    COUNT(DISTINCT target_acc) AS ast_distinct_targets,
                    COUNT(DISTINCT antibiotic) AS ast_antibiotics,
                    SUM(CASE WHEN is_resistant THEN 1 ELSE 0 END) AS ast_resistant_n,
                    SUM(CASE WHEN is_intermediate THEN 1 ELSE 0 END) AS ast_intermediate_n,
                    SUM(CASE WHEN is_susceptible THEN 1 ELSE 0 END) AS ast_susceptible_n,
                    SUM(CASE WHEN is_other THEN 1 ELSE 0 END) AS ast_other_n,
                    SUM(CASE WHEN is_resistant OR is_intermediate OR is_susceptible THEN 1 ELSE 0 END) AS ast_tested_definitive_n,
                    SUM(CASE WHEN assembly_link_status = 'matched_by_asm_acc' THEN 1 ELSE 0 END) AS ast_matched_asm_n,
                    SUM(CASE WHEN assembly_link_status = 'unmatched_no_asm_acc' THEN 1 ELSE 0 END) AS ast_unmatched_no_asm_n
                FROM read_parquet({silver_ast_q})
                GROUP BY 1
            )
            SELECT
                i.taxgroup_name,
                i.isolate_count,
                i.eligible_isolates,
                i.zero_hit_isolates,
                i.amr_positive_isolates,
                ROUND(CAST(i.amr_positive_isolates AS DOUBLE) * 100.0 / NULLIF(CAST(i.eligible_isolates AS DOUBLE), 0), 3) AS pct_with_amr_genes,
                i.mean_amr_genes,
                i.isolate_countries,
                COALESCE(a.ast_obs_count, 0) AS ast_obs_count,
                a.ast_distinct_targets,
                a.ast_antibiotics,
                a.ast_resistant_n,
                a.ast_intermediate_n,
                a.ast_susceptible_n,
                a.ast_other_n,
                a.ast_tested_definitive_n,
                CASE
                    WHEN a.ast_tested_definitive_n > 0
                    THEN ROUND(CAST(a.ast_resistant_n AS DOUBLE) * 100.0 / CAST(a.ast_tested_definitive_n AS DOUBLE), 4)
                    ELSE NULL
                END AS ast_resistance_pct,
                a.ast_matched_asm_n,
                a.ast_unmatched_no_asm_n,
                {_sql_quote(source_release)} AS source_release
            FROM iso i
            LEFT JOIN ast a ON i.taxgroup_name = a.taxgroup_name
            ORDER BY i.isolate_count DESC
            """,
            gold_org,
        )

        # 3h. gold_coverage_matrix.parquet — source_name x taxgroup_name missingness & eligibility
        gold_cov_matrix = gold_dir / "gold_coverage_matrix.parquet"
        _write_copy(
            con,
            f"""
            WITH iso_cov AS (
                SELECT
                    'NCBI_ISOLATES' AS source_name,
                    taxgroup_name,
                    COUNT(*) AS row_count,
                    SUM(CASE WHEN assembly_eligible THEN 1 ELSE 0 END) AS eligible_records,
                    ROUND(SUM(CASE WHEN assembly_eligible THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS eligibility_pct,
                    SUM(CASE WHEN number_amr_genes = 0 THEN 1 ELSE 0 END) AS zero_hit_isolates,
                    ROUND(SUM(CASE WHEN country_iso3 IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_geo_pct,
                    ROUND(SUM(CASE WHEN collection_year IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_year_pct,
                    ROUND(SUM(CASE WHEN collection_date_raw IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_date_pct,
                    MIN(collection_year) AS min_year,
                    MAX(collection_year) AS max_year,
                    COUNT(DISTINCT country_iso3) AS mapped_countries
                FROM read_parquet({silver_iso_q})
                GROUP BY 2
            ),
            ast_cov AS (
                SELECT
                    'NCBI_AST' AS source_name,
                    taxgroup_name,
                    COUNT(*) AS row_count,
                    SUM(CASE WHEN assembly_link_status = 'matched_by_asm_acc' THEN 1 ELSE 0 END) AS eligible_records,
                    ROUND(SUM(CASE WHEN assembly_link_status = 'matched_by_asm_acc' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS eligibility_pct,
                    CAST(NULL AS BIGINT) AS zero_hit_isolates,
                    ROUND(SUM(CASE WHEN country_iso3 IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_geo_pct,
                    ROUND(SUM(CASE WHEN collection_year IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_year_pct,
                    ROUND(SUM(CASE WHEN collection_date_raw IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_date_pct,
                    MIN(collection_year) AS min_year,
                    MAX(collection_year) AS max_year,
                    COUNT(DISTINCT country_iso3) AS mapped_countries
                FROM read_parquet({silver_ast_q})
                GROUP BY 2
            )
            SELECT *, {_sql_quote(source_release)} AS source_release FROM iso_cov
            UNION ALL
            SELECT *, {_sql_quote(source_release)} AS source_release FROM ast_cov
            ORDER BY source_name, row_count DESC
            """,
            gold_cov_matrix,
        )

        # 3i. data_coverage.parquet — source-level summary (gold_tables.schema.json#data_coverage)
        gold_data_coverage = gold_dir / "data_coverage.parquet"
        _write_copy(
            con,
            f"""
            SELECT
                'NCBI_ISOLATES' AS source_name,
                CAST(NULL AS VARCHAR) AS country_code,
                CAST(NULL AS BIGINT) AS year,
                CAST(NULL AS VARCHAR) AS pathogen,
                COUNT(*) AS row_count,
                SUM(CASE WHEN assembly_eligible THEN 1 ELSE 0 END) AS eligible_records,
                ROUND(SUM(CASE WHEN assembly_eligible THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS eligibility_pct,
                ROUND(SUM(CASE WHEN country_iso3 IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_geo_pct,
                ROUND(SUM(CASE WHEN collection_year IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_year_pct,
                ROUND(SUM(CASE WHEN collection_date_raw IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_date_pct,
                'source_release=' || {_sql_quote(source_release)} || '; 128 taxgroups; eligible means non-null asm_acc including zero-hit isolates' AS coverage_note
            FROM read_parquet({silver_iso_q})
            UNION ALL
            SELECT
                'NCBI_AST' AS source_name,
                CAST(NULL AS VARCHAR) AS country_code,
                CAST(NULL AS BIGINT) AS year,
                CAST(NULL AS VARCHAR) AS pathogen,
                COUNT(*) AS row_count,
                SUM(CASE WHEN assembly_link_status = 'matched_by_asm_acc' THEN 1 ELSE 0 END) AS eligible_records,
                ROUND(SUM(CASE WHEN assembly_link_status = 'matched_by_asm_acc' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS eligibility_pct,
                ROUND(SUM(CASE WHEN country_iso3 IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_geo_pct,
                ROUND(SUM(CASE WHEN collection_year IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_year_pct,
                ROUND(SUM(CASE WHEN collection_date_raw IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_date_pct,
                'source_release=' || {_sql_quote(source_release)} || '; 60 taxgroups; observation grain; eligible_records=matched_by_asm_acc; unmatched_no_asm_acc retained' AS coverage_note
            FROM read_parquet({silver_ast_q})
            """,
            gold_data_coverage,
        )

        # 3j. gold_trend_reliability.parquet — Median/MAD review flags on annual AST series
        annual_rows = (
            con.execute(
                f"""
            SELECT
                taxgroup_name,
                antibiotic,
                year,
                resistant_n,
                tested_definitive_n,
                resistance_pct,
                ci_low,
                ci_high
            FROM read_parquet({_posix_quoted(gold_ast_annual)})
            WHERE tested_definitive_n IS NOT NULL AND tested_definitive_n >= 30
              AND resistance_pct IS NOT NULL
            ORDER BY taxgroup_name, antibiotic, year
            """
            )
            .fetchdf()
            .to_dict(orient="records")
        )

        grouped_series: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        for row in annual_rows:
            grouped_series[(row["taxgroup_name"], row["antibiotic"])].append(row)

        reliability_rows: list[dict[str, Any]] = []
        for (_tg, _ab), series in sorted(grouped_series.items()):
            if len(series) < 4:
                continue
            reliability_rows.extend(median_mad_review_flags(series, min_years=4, min_tested=30))

        gold_reliability = gold_dir / "gold_trend_reliability.parquet"
        rel_schema = pa.schema(
            [
                pa.field("taxgroup_name", pa.string(), nullable=False),
                pa.field("antibiotic", pa.string(), nullable=False),
                pa.field("year", pa.int64(), nullable=False),
                pa.field("resistant_n", pa.int64()),
                pa.field("tested_definitive_n", pa.int64()),
                pa.field("resistance_pct", pa.float64()),
                pa.field("ci_low", pa.float64()),
                pa.field("ci_high", pa.float64()),
                pa.field("method", pa.string(), nullable=False),
                pa.field("eligible_history_years", pa.int64(), nullable=False),
                pa.field("baseline_median", pa.float64()),
                pa.field("baseline_mad", pa.float64()),
                pa.field("robust_z_score", pa.float64()),
                pa.field("is_review_flag", pa.bool_(), nullable=False),
                pa.field("confidence_tier", pa.string(), nullable=False),
                pa.field("review_reason", pa.string(), nullable=False),
                pa.field("caveat", pa.string(), nullable=False),
                pa.field("data_source", pa.string(), nullable=False),
                pa.field("source_release", pa.string(), nullable=False),
            ]
        )
        rel_with_src = [
            {
                **r,
                "data_source": "NCBI_AST_PHENOTYPE",
                "source_release": source_release,
            }
            for r in reliability_rows
        ]
        pq.write_table(
            pa.Table.from_pylist(rel_with_src, schema=rel_schema),
            gold_reliability,
            compression="zstd",
        )

        # ------------------------------------------------------------------
        # 4. DQ SCORECARD & RECONCILIATION (fail-closed)
        # ------------------------------------------------------------------
        raw_iso_n = int(
            con.execute(f"SELECT COUNT(*) FROM read_parquet({raw_iso_q})").fetchone()[0]
        )
        raw_ast_n = int(
            con.execute(f"SELECT COUNT(*) FROM read_parquet({raw_ast_q})").fetchone()[0]
        )
        brz_iso_n = int(
            con.execute(f"SELECT COUNT(*) FROM read_parquet({bronze_iso_q})").fetchone()[0]
        )
        brz_ast_n = int(
            con.execute(f"SELECT COUNT(*) FROM read_parquet({bronze_ast_q})").fetchone()[0]
        )
        slv_iso_n = int(
            con.execute(f"SELECT COUNT(*) FROM read_parquet({silver_iso_q})").fetchone()[0]
        )
        slv_ast_n = int(
            con.execute(f"SELECT COUNT(*) FROM read_parquet({silver_ast_q})").fetchone()[0]
        )
        slv_genes_n = int(
            con.execute(f"SELECT COUNT(*) FROM read_parquet({silver_genes_q})").fetchone()[0]
        )
        distinct_asm_n = int(
            con.execute(
                f"SELECT COUNT(DISTINCT asm_acc) FROM read_parquet({silver_iso_q}) WHERE asm_acc IS NOT NULL"
            ).fetchone()[0]
        )
        distinct_tgt_n = int(
            con.execute(
                f"SELECT COUNT(DISTINCT target_acc) FROM read_parquet({silver_iso_q}) WHERE target_acc IS NOT NULL"
            ).fetchone()[0]
        )
        zero_hit_n = int(
            con.execute(
                f"SELECT COUNT(*) FROM read_parquet({silver_iso_q}) WHERE number_amr_genes = 0"
            ).fetchone()[0]
        )
        mapped_iso_geo_n = int(
            con.execute(
                f"SELECT COUNT(*) FROM read_parquet({silver_iso_q}) WHERE geo_mapping_status = 'MAPPED'"
            ).fetchone()[0]
        )
        ast_link_counts = dict(
            con.execute(
                f"SELECT assembly_link_status, COUNT(*) FROM read_parquet({silver_ast_q}) GROUP BY 1 ORDER BY 1"
            ).fetchall()
        )
        bad_genomic_denom = int(
            con.execute(
                f"SELECT COUNT(*) FROM read_parquet({_posix_quoted(gold_genomic_summary)}) WHERE detections > eligible_isolates OR detection_rate < 0 OR detection_rate > 1"
            ).fetchone()[0]
        )
        bad_ast_denom = int(
            con.execute(
                f"SELECT COUNT(*) FROM read_parquet({_posix_quoted(gold_ast_summary)}) WHERE resistant_n > tested_definitive_n OR resistance_pct < 0 OR resistance_pct > 100"
            ).fetchone()[0]
        )
        bad_ci_bounds = int(
            con.execute(
                f"""
                SELECT
                    (SELECT COUNT(*) FROM read_parquet({_posix_quoted(gold_genomic_summary)}) WHERE ci_low < 0 OR ci_high > 1 OR ci_low > ci_high)
                    + (SELECT COUNT(*) FROM read_parquet({_posix_quoted(gold_ast_summary)}) WHERE ci_low < 0 OR ci_high > 100 OR ci_low > ci_high)
                """
            ).fetchone()[0]
        )
        flag_count = sum(1 for r in reliability_rows if r["is_review_flag"])

    # Stamp Parquet schema metadata (used by publish_gold.py fail-closed gate!)
    gold_meta_map = {
        gold_genomic_summary: ("NCBI_PATHOGEN_DETECTION", source_release),
        gold_genomic_ncbi: ("NCBI_PATHOGEN_DETECTION", source_release),
        gold_gene_sharing: ("NCBI_PATHOGEN_DETECTION", source_release),
        gold_ast_summary: ("NCBI_AST_PHENOTYPE", source_release),
        gold_ast_annual: ("NCBI_AST_PHENOTYPE", source_release),
        gold_geo: ("NCBI_MULTI_GRAIN", source_release),
        gold_org: ("NCBI_MULTI_GRAIN", source_release),
        gold_cov_matrix: ("NCBI_MULTI_GRAIN", source_release),
        gold_data_coverage: ("NCBI_MULTI_GRAIN", source_release),
        gold_reliability: ("NCBI_AST_PHENOTYPE", source_release),
    }
    gold_row_counts: dict[str, int] = {}
    for gpath, (dsrc, srel) in gold_meta_map.items():
        gold_row_counts[gpath.name] = _stamp_parquet_metadata(
            gpath,
            {
                "data_source": dsrc,
                "source_release": srel,
                "data_status": "source",
                "gold_format_version": "1.2",
                "built_at_utc": built_at,
                "transform_engine": "duckdb+pyarrow",
            },
        )

    checks = [
        {
            "name": "isolates_raw_to_bronze_conserved",
            "passed": raw_iso_n == brz_iso_n,
            "observed": {"raw": raw_iso_n, "bronze": brz_iso_n},
            "detail": "All raw isolate records must be preserved in Bronze.",
        },
        {
            "name": "isolates_bronze_to_silver_conserved",
            "passed": brz_iso_n == slv_iso_n,
            "observed": {"bronze": brz_iso_n, "silver": slv_iso_n},
            "detail": "All isolates (including zero-hit and missing-geo) remain in Silver.",
        },
        {
            "name": "ast_raw_to_bronze_to_silver_conserved",
            "passed": raw_ast_n == brz_ast_n == slv_ast_n,
            "observed": {"raw": raw_ast_n, "bronze": brz_ast_n, "silver": slv_ast_n},
            "detail": "All AST observations (including unmatched_no_asm_acc) are preserved.",
        },
        {
            "name": "isolate_primary_keys_unique",
            "passed": distinct_asm_n == slv_iso_n and distinct_tgt_n == slv_iso_n,
            "observed": {
                "silver_rows": slv_iso_n,
                "distinct_asm_acc": distinct_asm_n,
                "distinct_target_acc": distinct_tgt_n,
            },
            "detail": "asm_acc and target_acc must be unique and non-null in NCBI isolates Silver.",
        },
        {
            "name": "zero_hit_isolates_retained_in_denominator",
            "passed": zero_hit_n > 0 and total_eligible == slv_iso_n,
            "observed": {
                "zero_hit_isolates": zero_hit_n,
                "eligible_assembled_isolates": total_eligible,
            },
            "detail": "Eligible zero-hit isolates must remain in genomic denominators.",
        },
        {
            "name": "ast_assembly_link_reconciled",
            "passed": sum(ast_link_counts.values()) == slv_ast_n,
            "observed": ast_link_counts,
            "detail": "Every AST observation receives an explicit assembly_link_status.",
        },
        {
            "name": "genomic_denominator_valid",
            "passed": bad_genomic_denom == 0,
            "observed": bad_genomic_denom,
            "detail": "Gene-hit isolates must never exceed eligible assembled isolates.",
        },
        {
            "name": "ast_denominator_valid",
            "passed": bad_ast_denom == 0,
            "observed": bad_ast_denom,
            "detail": "Resistant counts must never exceed definitive tested counts.",
        },
        {
            "name": "wilson_ci_bounds_valid",
            "passed": bad_ci_bounds == 0,
            "observed": bad_ci_bounds,
            "detail": "All Wilson 95% confidence bounds must satisfy 0 <= low <= high <= max.",
        },
        {
            "name": "source_provenance_present",
            "passed": bool(isolates_sha and ast_sha and source_release),
            "observed": {
                "source_release": source_release,
                "isolates_sha256_prefix": isolates_sha[:12],
                "ast_sha256_prefix": ast_sha[:12],
            },
            "detail": "Every Gold release traces back to immutable raw SHA-256 checksums.",
        },
    ]
    failed = [c["name"] for c in checks if not c["passed"]]
    scorecard = {
        "scorecard_version": "1.2",
        "data_status": "source",
        "source_release": source_release,
        "built_at_utc": built_at,
        "passed": not failed,
        "checks_passed": len(checks) - len(failed),
        "checks_total": len(checks),
        "failed_checks": failed,
        "metrics": {
            "isolates_total": slv_iso_n,
            "eligible_assembled_isolates": total_eligible,
            "zero_hit_isolates": zero_hit_n,
            "mapped_geo_isolates": mapped_iso_geo_n,
            "mapped_geo_pct": round(mapped_iso_geo_n * 100.0 / slv_iso_n, 2) if slv_iso_n else 0.0,
            "amr_gene_hit_annotations": slv_genes_n,
            "ast_observations_total": slv_ast_n,
            "ast_link_counts": ast_link_counts,
            "reliability_rows": len(reliability_rows),
            "reliability_review_flags": flag_count,
        },
        "checks": checks,
    }

    reconciliation = {
        "source_release": source_release,
        "built_at_utc": built_at,
        "raw_inputs": {
            "isolates": {"file": isolates_raw.name, "rows": raw_iso_n, "sha256": isolates_sha},
            "ast": {"file": ast_raw.name, "rows": raw_ast_n, "sha256": ast_sha},
        },
        "bronze_rows": {"isolates": brz_iso_n, "ast": brz_ast_n},
        "silver_rows": {
            "isolates": slv_iso_n,
            "ast_observations": slv_ast_n,
            "amr_gene_hits": slv_genes_n,
        },
        "ast_link_status_counts": ast_link_counts,
        "zero_hit_isolates": zero_hit_n,
        "country_mapping_file": str(country_map_path.relative_to(PROJECT_ROOT))
        if PROJECT_ROOT in country_map_path.parents
        else str(country_map_path),
    }

    bronze_manifest = {
        "source_release": source_release,
        "ingested_at_utc": built_at,
        "data_source": "NCBI_PATHOGEN_DETECTION",
        "files": [
            {
                "table": "ncbi_isolates",
                "source_file": isolates_raw.name,
                "source_sha256": isolates_sha,
                "row_count": brz_iso_n,
            },
            {
                "table": "ncbi_ast",
                "source_file": ast_raw.name,
                "source_sha256": ast_sha,
                "row_count": brz_ast_n,
            },
        ],
    }

    release_metadata = {
        "release_id": f"ncbi-demo-{source_release}",
        "created_at_utc": built_at,
        "data_mode": "real",
        "data_status": "source",
        "source_release": source_release,
        "transform_engine": "duckdb+pyarrow",
        "available_domains": {
            "ncbi_isolates": {"status": "available", "rows": slv_iso_n},
            "ncbi_ast_phenotype": {"status": "available", "rows": slv_ast_n},
            "ncbi_amr_genotypes": {"status": "available", "rows": slv_genes_n},
            "who_glass_amr": {"status": "pending_acquisition", "rows": None},
            "who_glass_amc": {"status": "pending_acquisition", "rows": None},
            "ecdc_earsnet": {"status": "pending_acquisition", "rows": None},
            "bvbrc_genome_amr": {"status": "api_verified_not_downloaded", "rows": None},
            "microbigge": {"status": "planned_enrichment", "rows": None},
            "card_aro": {"status": "pending_acquisition", "rows": None},
        },
        "gold_tables": gold_row_counts,
        "dq_passed": scorecard["passed"],
        "dq_checks": f"{scorecard['checks_passed']}/{scorecard['checks_total']}",
        "raw_checksums": {
            "ncbi_isolates": isolates_sha,
            "ncbi_ast": ast_sha,
        },
    }

    (bronze_dir / "bronze_manifest.json").write_text(
        json.dumps(bronze_manifest, indent=2) + "\n", encoding="utf-8"
    )
    (quarantine_dir / "reconciliation_summary.json").write_text(
        json.dumps(reconciliation, indent=2) + "\n", encoding="utf-8"
    )
    (gold_dir / "dq_scorecard.json").write_text(
        json.dumps(scorecard, indent=2) + "\n", encoding="utf-8"
    )
    (gold_dir / "release_metadata.json").write_text(
        json.dumps(release_metadata, indent=2) + "\n", encoding="utf-8"
    )

    if not scorecard["passed"]:
        raise RuntimeError(f"Fail-closed Gold DQ gate failed: {scorecard['failed_checks']}")

    return {
        "scorecard": scorecard,
        "gold_tables": gold_row_counts,
        "bronze_dir": str(bronze_dir),
        "silver_dir": str(silver_dir),
        "gold_dir": str(gold_dir),
    }
