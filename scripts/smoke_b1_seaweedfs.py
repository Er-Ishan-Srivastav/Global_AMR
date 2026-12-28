#!/usr/bin/env python3
"""Gate B1 smoke verification: SeaweedFS S3, Iceberg REST, and local Parquet fallback."""
from __future__ import annotations

import os
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path


def _http_probe(url: str, retries: int = 10, delay: float = 1.0) -> tuple[int | None, str]:
    last_err = ""
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=5) as resp:
                return resp.status, resp.read(200).decode("utf-8", errors="replace").strip()
        except urllib.error.HTTPError as exc:
            return exc.code, str(exc.reason)
        except Exception as exc:
            last_err = str(exc)
            if attempt < retries - 1:
                time.sleep(delay)
    return None, last_err


def main() -> int:
    s3_url = os.environ.get("SEAWEED_S3_ENDPOINT", "http://localhost:8333")
    master_url = os.environ.get("SEAWEED_MASTER_URL", "http://localhost:9333")
    rest_url = os.environ.get("SEAWEED_ICEBERG_REST_URI", "http://localhost:8181")

    print("=== 1. Local Parquet + DuckDB Fallback Check ===")
    import duckdb
    import pyarrow as pa
    import pyarrow.parquet as pq

    with tempfile.TemporaryDirectory() as tmp:
        pq_path = Path(tmp) / "smoke.parquet"
        pq.write_table(pa.table({"country_iso3": ["IND", "GBR"], "tested_n": [120, 95]}), pq_path)
        rows = duckdb.connect(":memory:").execute(
            "SELECT COUNT(*), SUM(tested_n) FROM read_parquet(?)", [str(pq_path)]
        ).fetchone()
        assert rows == (2, 215), f"Unexpected DuckDB fallback result: {rows}"
        print(f"PASS DuckDB local Parquet fallback verified: {rows}")

    print("\n=== 2. SeaweedFS Master & Iceberg REST Probes ===")
    m_code, m_msg = _http_probe(f"{master_url}/cluster/status")
    print(f"Master ({master_url}/cluster/status): status={m_code} body={m_msg[:120]}")
    r_code, r_msg = _http_probe(f"{rest_url}/v1/config")
    print(f"Iceberg REST ({rest_url}/v1/config): status={r_code} body={r_msg[:120]}")

    print("\n=== 3. SeaweedFS S3 Write/Read/Delete Smoke Test ===")
    import boto3
    from botocore.config import Config

    s3 = boto3.client(
        "s3",
        endpoint_url=s3_url,
        aws_access_key_id=os.environ.get("AWS_ACCESS_KEY_ID", "amr_local_key"),
        aws_secret_access_key=os.environ.get("AWS_SECRET_ACCESS_KEY", "amr_local_secret_change_me"),
        region_name="us-east-1",
        config=Config(s3={"addressing_style": "path"}),
    )
    bucket = "amr-b1-smoke"
    try:
        s3.create_bucket(Bucket=bucket)
    except Exception:
        pass
    s3.put_object(Bucket=bucket, Key="health.txt", Body=b"seaweedfs-ok")
    body = s3.get_object(Bucket=bucket, Key="health.txt")["Body"].read()
    assert body == b"seaweedfs-ok", f"Unexpected S3 object payload: {body!r}"
    s3.delete_object(Bucket=bucket, Key="health.txt")
    print(f"PASS SeaweedFS S3 round-trip verified at {s3_url} (bucket={bucket})")

    if m_code != 200:
        print("WARN: SeaweedFS Master did not return HTTP 200.", file=sys.stderr)
        return 1
    if r_code is None:
        print("WARN: Iceberg REST port 8181 unreachable after retries.", file=sys.stderr)
        return 1
    print(f"PASS SeaweedFS Iceberg REST reachable at {rest_url} (HTTP {r_code})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
