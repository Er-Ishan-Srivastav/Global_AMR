#!/usr/bin/env python3
"""Gate G2 verification: live PySpark 3.5 -> SeaweedFS Iceberg REST commit & restart persistence.

Phases:
  --phase write          Create namespace & Iceberg v2 table, write 3 rows, commit & verify snapshot
  --phase verify-persist After `docker compose --profile core restart seaweedfs`, verify persistence
  --phase cleanup        Drop test Iceberg table and namespace
  --phase full           Run write -> verify-persist (in-process) -> cleanup
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = "lakehouse"
NAMESPACE = "amr_g2_verify"
TABLE = f"{CATALOG}.{NAMESPACE}.clinical_smoke"
EXPECTED_ROWS = [
    ("IND", 2024, "Klebsiella pneumoniae", "Carbapenems", 6088, 9888),
    ("GBR", 2024, "Escherichia coli", "Carbapenems", 45, 11200),
    ("FRA", 2024, "Escherichia coli", "3rd-gen Cephalosporins", 980, 12450),
]


def _start_spark():
    for item in (str(ROOT), str(ROOT / "src")):
        if item not in sys.path:
            sys.path.insert(0, item)
    os.environ["AMR_SPARK_STORAGE_MODE"] = "iceberg_seaweedfs"
    from amr_platform.transforms.spark_session import create_spark

    return create_spark()


def _verify_table_and_snapshots(spark) -> dict[str, object]:
    rows = spark.sql(f"SELECT * FROM {TABLE} ORDER BY country_iso3").collect()
    if len(rows) != len(EXPECTED_ROWS):
        raise RuntimeError(f"Expected {len(EXPECTED_ROWS)} rows, got {len(rows)}")
    snapshots = spark.sql(
        f"SELECT snapshot_id, operation, committed_at FROM {TABLE}.snapshots"
    ).collect()
    if not snapshots:
        raise RuntimeError(f"No committed Iceberg snapshots found for {TABLE}")
    schema_cols = [field.name for field in spark.table(TABLE).schema.fields]
    return {
        "table": TABLE,
        "row_count": len(rows),
        "schema_columns": schema_cols,
        "snapshot_count": len(snapshots),
        "latest_snapshot_id": int(snapshots[-1]["snapshot_id"]),
        "latest_operation": str(snapshots[-1]["operation"]),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--phase",
        choices=("write", "verify-persist", "cleanup", "full"),
        default="full",
    )
    args = parser.parse_args()

    spark = _start_spark()
    try:
        if args.phase in {"write", "full"}:
            spark.sql(f"CREATE NAMESPACE IF NOT EXISTS {CATALOG}.{NAMESPACE}")
            spark.sql(f"DROP TABLE IF EXISTS {TABLE} PURGE")
            spark.sql(
                f"""
                CREATE TABLE {TABLE} (
                    country_iso3 STRING,
                    year INT,
                    pathogen STRING,
                    antibiotic_class STRING,
                    resistant_count INT,
                    tested_count INT
                )
                USING iceberg
                TBLPROPERTIES ('format-version'='2')
                """
            )
            df = spark.createDataFrame(
                EXPECTED_ROWS,
                [
                    "country_iso3",
                    "year",
                    "pathogen",
                    "antibiotic_class",
                    "resistant_count",
                    "tested_count",
                ],
            )
            df.writeTo(TABLE).append()
            summary = _verify_table_and_snapshots(spark)
            print("PASS G2 Spark -> SeaweedFS Iceberg write + commit verified:")
            print(json.dumps(summary, indent=2))

        if args.phase == "verify-persist":
            summary = _verify_table_and_snapshots(spark)
            print("PASS G2 Spark -> SeaweedFS Iceberg restart persistence verified:")
            print(json.dumps(summary, indent=2))

        if args.phase in {"cleanup", "full"}:
            spark.sql(f"DROP TABLE IF EXISTS {TABLE} PURGE")
            spark.sql(f"DROP NAMESPACE IF EXISTS {CATALOG}.{NAMESPACE}")
            print(f"PASS Cleaned up {TABLE} and {CATALOG}.{NAMESPACE}")
        return 0
    finally:
        spark.stop()


if __name__ == "__main__":
    raise SystemExit(main())
