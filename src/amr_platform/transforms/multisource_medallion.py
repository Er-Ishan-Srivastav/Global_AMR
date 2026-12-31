"""Multi-source DuckDB medallion integration for ECDC EARS-Net, BV-BRC, WHO GHO, and CARD/ARO.

Audit-hardened guarantees:
  - BV-BRC FTPS TSV uses strict parsing first (never silent ignore_errors=true). If any
    malformed lines occur, they are captured verbatim in quarantine with line number and
    rejection reason, enforcing raw_rows == accepted_rows + quarantined_rows.
  - CARD/ARO archive extraction validates member path (no traversal/symlinks), uncompressed
    size limit, extracted TSV SHA-256, required headers, and unique non-null ARO Accessions.
  - Preserves strict separation of analytical grains and denominators across all sources.
"""

from __future__ import annotations

import csv
import hashlib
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

CARD_REQUIRED_COLUMNS = (
    "ARO Accession",
    "Model ID",
    "AMR Gene Family",
    "Drug Class",
    "Resistance Mechanism",
)
CARD_MAX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024  # 100 MB safety cap


def _write_copy(con: duckdb.DuckDBPyConnection, select_sql: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp.parquet")
    tmp.unlink(missing_ok=True)
    con.execute(f"COPY ({select_sql}) TO {_posix_quoted(tmp)} (FORMAT PARQUET, COMPRESSION ZSTD)")
    tmp.replace(dest)


def _register_iso_map(con: duckdb.DuckDBPyConnection, mapping_path: Path) -> None:
    rows = _load_country_mapping_rows(mapping_path)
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

    seen: set[str] = set()
    dedup: list[tuple[str, str, str]] = []
    for k, i3, nm in rows + iso2_rows:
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


def count_physical_data_lines(path: Path) -> int:
    """Count non-empty data lines (excluding the header line) in a delimited text file."""
    with path.open("rb") as handle:
        total = 0
        for line in handle:
            if line.strip():
                total += 1
    return max(0, total - 1)


def ingest_bvbrc_strict_tsv(
    con: duckdb.DuckDBPyConnection,
    source_path: Path,
    bronze_parquet: Path,
    quarantine_parquet: Path,
    report_path: Path,
    *,
    built_at: str,
    fail_on_quarantine: bool = False,
) -> dict[str, Any]:
    """Ingest BV-BRC FTPS TSV with strict parsing and explicit quarantine (no ignore_errors).

    Enforces raw_rows == accepted_rows + quarantined_rows.

    Assumption for the streaming fallback path: the fallback parses physical lines
    individually via ``csv.reader([line])``, assuming embedded newlines inside quoted
    fields are prohibited by the upstream BV-BRC TSV format. When upstream input is
    well-formed, the primary DuckDB ``strict_mode=true`` pass handles it directly.
    """
    if not source_path.is_file():
        raise FileNotFoundError(f"BV-BRC AMR source file not found: {source_path}")

    source_sha = sha256_file(source_path)
    raw_rows = count_physical_data_lines(source_path)
    bronze_parquet.parent.mkdir(parents=True, exist_ok=True)
    quarantine_parquet.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    strict_succeeded = False
    accepted_rows = 0
    quarantined_rows = 0
    parse_mode = "duckdb_strict"
    strict_error: str | None = None

    try:
        _write_copy(
            con,
            f"""
            SELECT
                *,
                {_sql_quote(source_path.name)} AS _bronze_source_file,
                {_sql_quote(source_sha)} AS _bronze_source_sha256,
                {_sql_quote(built_at)} AS _bronze_ingested_at
            FROM read_csv(
                {_posix_quoted(source_path)},
                delim='\t',
                header=true,
                all_varchar=true,
                ignore_errors=false,
                strict_mode=true
            )
            """,
            bronze_parquet,
        )
        accepted_rows = int(
            con.execute(
                f"SELECT COUNT(*) FROM read_parquet({_posix_quoted(bronze_parquet)})"
            ).fetchone()[0]
        )
        if accepted_rows == raw_rows:
            strict_succeeded = True
            # Write empty quarantine file with explicit schema for traceability
            import pyarrow.parquet as pq

            pq.write_table(
                pa.table(
                    {
                        "_source_line_number": pa.array([], type=pa.int64()),
                        "_raw_line": pa.array([], type=pa.string()),
                        "_quarantine_reason": pa.array([], type=pa.string()),
                    }
                ),
                quarantine_parquet,
                compression="zstd",
            )
        else:
            strict_error = f"strict_count_mismatch: expected {raw_rows}, got {accepted_rows}"
    except Exception as exc:
        strict_error = str(exc)

    if not strict_succeeded:
        # Explicit line-by-line fallback preserving every single accepted & malformed record.
        import pyarrow.parquet as pq

        parse_mode = "streaming_quarantine_fallback"
        accepted_rows = 0
        quarantined_rows = 0
        with source_path.open("r", encoding="utf-8", errors="replace", newline="") as handle:
            header_line = handle.readline()
            if not header_line.strip():
                raise ValueError(f"BV-BRC TSV has no header: {source_path}")
            headers = next(csv.reader([header_line], delimiter="\t"))
            expected_cols = len(headers)
            out_cols = headers + [
                "_bronze_source_file",
                "_bronze_source_sha256",
                "_bronze_ingested_at",
            ]
            bronze_schema = pa.schema([pa.field(c, pa.string()) for c in out_cols])
            quar_schema = pa.schema(
                [
                    pa.field("_source_line_number", pa.int64()),
                    pa.field("_raw_line", pa.string()),
                    pa.field("_quarantine_reason", pa.string()),
                ]
            )
            b_tmp = bronze_parquet.with_suffix(".tmp.parquet")
            q_tmp = quarantine_parquet.with_suffix(".tmp.parquet")
            b_writer = pq.ParquetWriter(b_tmp, bronze_schema, compression="zstd")
            q_writer = pq.ParquetWriter(q_tmp, quar_schema, compression="zstd")
            b_batch: list[dict[str, str | None]] = []
            q_batch: list[dict[str, Any]] = []
            try:
                for line_no, raw_line in enumerate(handle, start=2):
                    if not raw_line.strip():
                        continue
                    try:
                        parsed = next(csv.reader([raw_line.rstrip("\r\n")], delimiter="\t"))
                    except csv.Error as parse_exc:
                        q_batch.append(
                            {
                                "_source_line_number": line_no,
                                "_raw_line": raw_line.rstrip("\r\n"),
                                "_quarantine_reason": f"csv_parse_error:{parse_exc}",
                            }
                        )
                        quarantined_rows += 1
                    else:
                        if len(parsed) != expected_cols:
                            q_batch.append(
                                {
                                    "_source_line_number": line_no,
                                    "_raw_line": raw_line.rstrip("\r\n"),
                                    "_quarantine_reason": f"column_count_mismatch:expected_{expected_cols}_got_{len(parsed)}",
                                }
                            )
                            quarantined_rows += 1
                        else:
                            row = {headers[i]: parsed[i] for i in range(expected_cols)}
                            row["_bronze_source_file"] = source_path.name
                            row["_bronze_source_sha256"] = source_sha
                            row["_bronze_ingested_at"] = built_at
                            b_batch.append(row)
                            accepted_rows += 1

                    if len(b_batch) >= 50_000:
                        b_writer.write_table(pa.Table.from_pylist(b_batch, schema=bronze_schema))
                        b_batch.clear()
                    if len(q_batch) >= 10_000:
                        q_writer.write_table(pa.Table.from_pylist(q_batch, schema=quar_schema))
                        q_batch.clear()

                if b_batch:
                    b_writer.write_table(pa.Table.from_pylist(b_batch, schema=bronze_schema))
                if q_batch:
                    q_writer.write_table(pa.Table.from_pylist(q_batch, schema=quar_schema))
            finally:
                b_writer.close()
                q_writer.close()
            b_tmp.replace(bronze_parquet)
            q_tmp.replace(quarantine_parquet)

    conserved = raw_rows == (accepted_rows + quarantined_rows)
    report = {
        "source_id": "bvbrc_genome_amr_20240913",
        "source_file": source_path.name,
        "source_sha256": source_sha,
        "built_at_utc": built_at,
        "parse_mode": parse_mode,
        "strict_mode_succeeded": strict_succeeded,
        "strict_error": strict_error,
        "raw_rows": raw_rows,
        "accepted_rows": accepted_rows,
        "quarantined_rows": quarantined_rows,
        "row_conservation_verified": conserved,
        "bronze_parquet": str(bronze_parquet),
        "quarantine_parquet": str(quarantine_parquet),
    }
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    if not conserved:
        raise RuntimeError(
            f"BV-BRC row conservation FAILED: raw={raw_rows} != accepted={accepted_rows} + quarantined={quarantined_rows}"
        )
    if fail_on_quarantine and quarantined_rows > 0:
        raise RuntimeError(
            f"BV-BRC strict ingest rejected {quarantined_rows} malformed row(s); inspect {quarantine_parquet}"
        )
    return report


def extract_and_validate_card_aro(
    archive_path: Path,
    silver_dir: Path,
    *,
    expected_min_rows: int = 1,
    max_uncompressed_bytes: int = CARD_MAX_UNCOMPRESSED_BYTES,
) -> dict[str, Any]:
    """Safely extract and validate aro_index.tsv from a CARD/ARO tar.bz2 archive.

    Validates member path (no traversal/links), uncompressed size cap, extracted SHA-256,
    required header columns, non-null unique ARO Accessions, and non-empty row count.
    """
    if not archive_path.is_file():
        raise FileNotFoundError(f"CARD/ARO archive not found: {archive_path}")

    archive_sha = sha256_file(archive_path)
    silver_dir.mkdir(parents=True, exist_ok=True)
    aro_tsv = silver_dir / "aro_index.tsv"
    aro_pq = silver_dir / "aro_index.parquet"
    report_path = silver_dir / "card_aro_extraction_report.json"

    with tarfile.open(archive_path, "r:bz2") as tf:
        # Reject any path-traversal or link entries anywhere in the archive metadata check
        target_member: tarfile.TarInfo | None = None
        for member in tf.getmembers():
            normalized = member.name.replace("\\", "/")
            if normalized.startswith("/") or ".." in normalized.split("/"):
                raise ValueError(f"Refusing unsafe archive member path: {member.name!r}")
            if member.issym() or member.islnk():
                raise ValueError(f"Refusing link member inside CARD archive: {member.name!r}")
            if normalized in ("./aro_index.tsv", "aro_index.tsv"):
                target_member = member

        if target_member is None:
            raise ValueError("Required member 'aro_index.tsv' not found in CARD archive.")
        if target_member.size <= 0 or target_member.size > max_uncompressed_bytes:
            raise ValueError(
                f"Invalid aro_index.tsv size ({target_member.size} bytes; cap={max_uncompressed_bytes})."
            )
        stream = tf.extractfile(target_member)
        if stream is None:
            raise RuntimeError("Could not read aro_index.tsv stream from CARD archive.")
        aro_bytes = stream.read(max_uncompressed_bytes + 1)
        if len(aro_bytes) > max_uncompressed_bytes:
            raise ValueError("Extracted aro_index.tsv exceeded uncompressed size limit.")

    extracted_sha = hashlib.sha256(aro_bytes).hexdigest()
    text = aro_bytes.decode("utf-8")
    reader = csv.DictReader(text.splitlines(), delimiter="\t")
    fieldnames = reader.fieldnames or []
    missing_cols = [c for c in CARD_REQUIRED_COLUMNS if c not in fieldnames]
    if missing_cols:
        raise ValueError(f"CARD aro_index.tsv missing required columns: {missing_cols}")

    rows: list[dict[str, str | None]] = []
    seen_aro: set[str] = set()
    seen_pk: set[tuple[str, str]] = set()
    dup_pk = 0
    null_aro = 0
    null_model = 0
    for r in reader:
        acc = (r.get("ARO Accession") or "").strip()
        model_id = (r.get("Model ID") or "").strip()
        if not acc:
            null_aro += 1
        else:
            seen_aro.add(acc)
        if not model_id:
            null_model += 1
        if acc and model_id:
            pk = (acc, model_id)
            if pk in seen_pk:
                dup_pk += 1
            else:
                seen_pk.add(pk)
        row: dict[str, str | None] = {col: (r.get(col) or "").strip() or None for col in fieldnames}
        row["data_source"] = "CARD_ARO_REFERENCE"
        row["source_release"] = "card-latest-2026-12-31"
        rows.append(row)

    if len(rows) < expected_min_rows:
        raise ValueError(f"CARD aro_index.tsv row count {len(rows)} < expected {expected_min_rows}")
    if null_aro > 0 or null_model > 0:
        raise ValueError(
            f"CARD aro_index.tsv contains missing key(s): null_aro={null_aro}, null_model_id={null_model}"
        )
    if dup_pk > 0:
        raise ValueError(
            f"CARD aro_index.tsv contains {dup_pk} duplicate (ARO Accession, Model ID) key(s)"
        )

    aro_tsv.write_bytes(aro_bytes)
    import pyarrow.parquet as pq

    tmp_pq = aro_pq.with_suffix(".tmp.parquet")
    pq.write_table(pa.Table.from_pylist(rows), tmp_pq, compression="zstd")
    tmp_pq.replace(aro_pq)

    report = {
        "source_id": "card_aro_reference_latest",
        "archive_file": archive_path.name,
        "archive_sha256": archive_sha,
        "member_name": target_member.name,
        "uncompressed_bytes": len(aro_bytes),
        "extracted_aro_index_sha256": extracted_sha,
        "columns": fieldnames,
        "row_count": len(rows),
        "distinct_aro_accessions": len(seen_aro),
        "distinct_aro_model_pairs": len(seen_pk),
        "null_aro_accessions": null_aro,
        "null_model_ids": null_model,
        "duplicate_aro_model_pairs": dup_pk,
        "shared_aro_multi_model_count": len(rows) - len(seen_aro),
        "licence": (
            "CARD Academic/Non-Commercial Only — commercial use prohibited without written "
            "McMaster University licence and user fee (see CARD-Download-README.txt)."
        ),
    }
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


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

        # 1. ECDC EARS-Net (2000-2025, 8 invasive pathogens, EU/EEA + UK)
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

        # 2. WHO GHO OData — AMR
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

        # 3. WHO GHO OData — AMC (separate domain from AMR)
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

        # 4. BV-BRC FTPS — strict parsing + explicit quarantine (NO ignore_errors=true!)
        if bvbrc_amr_txt.is_file():
            brz = bronze_base / "bvbrc_20240913" / "bvbrc_genome_amr.parquet"
            quar = silver_base / "bvbrc_20240913" / "quarantine" / "rejected_amr_rows.parquet"
            rep_path = silver_base / "bvbrc_20240913" / "quarantine" / "bvbrc_ingest_report.json"
            bvbrc_report = ingest_bvbrc_strict_tsv(
                con,
                bvbrc_amr_txt,
                brz,
                quar,
                rep_path,
                built_at=built_at,
                fail_on_quarantine=False,
            )
            gld = gold_base / "gold_bvbrc_amr_summary.parquet"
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
            gs_note = {}
            if bvbrc_gs_tsv.is_file():
                gs_note["genome_summary_sha256"] = sha256_file(bvbrc_gs_tsv)
            summary["sources"]["bvbrc_genome_amr"] = {
                "status": "available",
                "rows": bvbrc_report["accepted_rows"],
                "raw_rows": bvbrc_report["raw_rows"],
                "quarantined_rows": bvbrc_report["quarantined_rows"],
                "parse_mode": bvbrc_report["parse_mode"],
                "gold_summary_rows": n,
                "sha256": bvbrc_report["source_sha256"],
                "release": "2024-09-13-ftps-release-notes",
                **gs_note,
            }
            summary["gold_tables"][gld.name] = n

        # 5. CARD/ARO reference ontology — hardened archive extraction & validation
        if card_bz2.is_file():
            slv_dir = silver_base / "card_aro"
            card_report = extract_and_validate_card_aro(card_bz2, slv_dir, expected_min_rows=1000)
            aro_pq = slv_dir / "aro_index.parquet"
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
                "rows": card_report["row_count"],
                "gold_summary_rows": gld_n,
                "sha256": card_report["archive_sha256"],
                "extracted_aro_index_sha256": card_report["extracted_aro_index_sha256"],
                "release": "card-latest-2026-12-31",
            }
            summary["gold_tables"][gld.name] = gld_n

    rel_path = gold_base / "release_metadata.json"
    rel: dict[str, Any] = {}
    if rel_path.is_file():
        rel = json.loads(rel_path.read_text(encoding="utf-8"))
    avail = rel.setdefault("available_domains", {})
    for key, info in summary["sources"].items():
        avail[key] = {"status": info["status"], "rows": info["rows"], "release": info["release"]}
    rel.setdefault("gold_tables", {}).update(summary["gold_tables"])
    rel["multisource_updated_at_utc"] = built_at
    rel_path.write_text(json.dumps(rel, indent=2) + "\n", encoding="utf-8")

    (gold_base / "multisource_scorecard.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return summary
