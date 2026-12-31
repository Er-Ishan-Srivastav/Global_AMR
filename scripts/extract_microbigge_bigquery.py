#!/usr/bin/env python3
"""Bounded BigQuery extraction for NCBI MicroBIGG-E (`ncbi-pathogen-detect.pdbrowser.microbigge`).

Verified live column names (2026-12-31):
  - start_on_contig, end_on_contig (NOT start/stop)
  - amr_method, pct_ref_coverage, pct_ref_identity (NOT method/pct_coverage_of_reference)

Runs three compact, free-tier-friendly aggregations (total ~14.7 GB scan vs 1 TB/month free tier)
with explicit maximum_bytes_billed caps:
  1. Taxgroup AMR hit/assembly/contig universe (~1.95 GB)
  2. All-taxgroup core AMR element summary w/ avg coverage & identity (~7.58 GB)
  3. Priority 8-pathogen same-contig AMR gene co-occurrence (~5.13 GB, descriptive non-causal)

Saves immutable snapshots + metadata JSON under data/raw/microbigge/ (gitignored) and writes
provenance-stamped Gold Parquet marts under data/gold/.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from google.cloud import bigquery

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw" / "microbigge"
GOLD_DIR = ROOT / "data" / "gold"
RELEASE = "microbigge-2026-12-31"

TAXGROUP_SQL = """
SELECT
  taxgroup_name,
  COUNT(*) AS amr_hit_rows,
  COUNT(DISTINCT asm_acc) AS assemblies_with_amr_hit,
  COUNT(DISTINCT contig_acc) AS contigs_with_amr_hit
FROM `ncbi-pathogen-detect.pdbrowser.microbigge`
WHERE type = 'AMR'
GROUP BY taxgroup_name
ORDER BY amr_hit_rows DESC
"""

ELEMENT_SQL = """
SELECT
  taxgroup_name,
  element_symbol,
  class AS drug_class,
  subclass AS drug_subclass,
  amr_method,
  COUNT(*) AS hit_rows,
  COUNT(DISTINCT asm_acc) AS assemblies_with_hit,
  COUNT(DISTINCT contig_acc) AS contigs_with_hit,
  ROUND(AVG(pct_ref_coverage), 2) AS avg_ref_coverage,
  ROUND(AVG(pct_ref_identity), 2) AS avg_ref_identity
FROM `ncbi-pathogen-detect.pdbrowser.microbigge`
WHERE type = 'AMR' AND scope = 'core'
GROUP BY 1, 2, 3, 4, 5
HAVING hit_rows >= 20
ORDER BY hit_rows DESC
"""

COOCCUR_SQL = """
WITH hits AS (
  SELECT DISTINCT taxgroup_name, asm_acc, contig_acc, element_symbol
  FROM `ncbi-pathogen-detect.pdbrowser.microbigge`
  WHERE type = 'AMR'
    AND scope = 'core'
    AND contig_acc IS NOT NULL
    AND asm_acc IS NOT NULL
    AND taxgroup_name IN (
      'Klebsiella pneumoniae',
      'E.coli and Shigella',
      'Acinetobacter baumannii',
      'Pseudomonas aeruginosa',
      'Staphylococcus aureus',
      'Enterococcus faecium',
      'Streptococcus pneumoniae',
      'Salmonella enterica'
    )
)
SELECT
  a.taxgroup_name,
  a.element_symbol AS gene_a,
  b.element_symbol AS gene_b,
  COUNT(*) AS shared_contigs
FROM hits a
JOIN hits b
  ON a.taxgroup_name = b.taxgroup_name
 AND a.asm_acc = b.asm_acc
 AND a.contig_acc = b.contig_acc
 AND a.element_symbol < b.element_symbol
GROUP BY 1, 2, 3
HAVING shared_contigs >= 50
ORDER BY shared_contigs DESC
"""


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _stamp_table(table: pa.Table, *, built_at: str, note: str) -> pa.Table:
    existing = dict(table.schema.metadata or {})
    existing.update(
        {
            b"data_status": b"source",
            b"data_source": b"NCBI_MicroBIGG-E",
            b"source_release": RELEASE.encode("utf-8"),
            b"built_at_utc": built_at.encode("utf-8"),
            b"scientific_note": note.encode("utf-8"),
        }
    )
    return table.replace_schema_metadata(existing)


def _run_to_parquet(
    client: bigquery.Client,
    name: str,
    sql: str,
    raw_dest: Path,
    *,
    max_bytes_billed: int,
    built_at: str,
    gold_dest: Path | None = None,
    note: str = "",
) -> dict:
    cfg = bigquery.QueryJobConfig(
        use_query_cache=True,
        maximum_bytes_billed=max_bytes_billed,
    )
    job = client.query(sql, job_config=cfg)
    result = job.result()
    table = result.to_arrow(create_bqstorage_client=False)
    table = _stamp_table(table, built_at=built_at, note=note)

    raw_dest.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, raw_dest, compression="zstd")
    raw_sha = sha256_file(raw_dest)

    if gold_dest is not None:
        gold_dest.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(table, gold_dest, compression="zstd")

    meta = {
        "name": name,
        "job_id": job.job_id,
        "bytes_processed": job.total_bytes_processed,
        "bytes_billed": job.total_bytes_billed,
        "rows": table.num_rows,
        "columns": table.schema.names,
        "raw_file": str(raw_dest.relative_to(ROOT).as_posix()),
        "raw_size_bytes": raw_dest.stat().st_size,
        "sha256": raw_sha,
        "gold_file": str(gold_dest.relative_to(ROOT).as_posix()) if gold_dest else None,
        "source_release": RELEASE,
        "built_at_utc": built_at,
    }
    print(
        f"[{name}] job={job.job_id} rows={table.num_rows:,} "
        f"billed={job.total_bytes_billed:,} B sha256={raw_sha[:12]}…",
        flush=True,
    )
    return meta


def main() -> int:
    built_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    client = bigquery.Client()
    manifest = {
        "source": "ncbi-pathogen-detect.pdbrowser.microbigge",
        "source_release": RELEASE,
        "built_at_utc": built_at,
        "billing_project": client.project,
        "extracts": [],
    }
    manifest["extracts"].append(
        _run_to_parquet(
            client,
            "microbigge_taxgroup_universe",
            TAXGROUP_SQL,
            RAW_DIR / "microbigge_taxgroup_universe_20261231.parquet",
            max_bytes_billed=6 * 1024**3,
            built_at=built_at,
            note="Taxgroup-level MicroBIGG-E AMR element universe.",
        )
    )
    manifest["extracts"].append(
        _run_to_parquet(
            client,
            "microbigge_element_summary",
            ELEMENT_SQL,
            RAW_DIR / "microbigge_element_summary_20261231.parquet",
            max_bytes_billed=12 * 1024**3,
            built_at=built_at,
            gold_dest=GOLD_DIR / "gold_microbigge_element_summary.parquet",
            note="Element/contig-level AMR hits (scope=core, >=20 hits); separate from isolate prevalence.",
        )
    )
    manifest["extracts"].append(
        _run_to_parquet(
            client,
            "microbigge_contig_cooccurrence",
            COOCCUR_SQL,
            RAW_DIR / "microbigge_contig_cooccurrence_20261231.parquet",
            max_bytes_billed=10 * 1024**3,
            built_at=built_at,
            gold_dest=GOLD_DIR / "gold_contig_cooccurrence.parquet",
            note="Descriptive same-contig AMR gene co-occurrence (non-causal; does NOT prove plasmid transfer or transmission).",
        )
    )

    meta_path = RAW_DIR / "microbigge_extract_metadata_20261231.json"
    meta_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    total_billed = sum(e["bytes_billed"] or 0 for e in manifest["extracts"])
    print(f"DONE. Total billed: {total_billed:,} bytes ({total_billed / 1024**3:.2f} GB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
