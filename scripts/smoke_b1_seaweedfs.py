#!/usr/bin/env python3
"""Gate B1/G2 smoke check: DuckDB fallback, SeaweedFS least-privilege IAM, S3, and Iceberg REST."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


def _http_request(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    retries: int = 10,
    delay: float = 1.0,
) -> tuple[int | None, str]:
    last_err = ""
    for attempt in range(retries):
        req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                return resp.status, resp.read(8192).decode("utf-8", errors="replace").strip()
        except urllib.error.HTTPError as exc:
            err_body = exc.read(500).decode("utf-8", errors="replace").strip()
            return exc.code, err_body or str(exc.reason)
        except Exception as exc:
            last_err = str(exc)
            if attempt < retries - 1:
                time.sleep(delay)
    return None, last_err


def _get_iceberg_headers(rest_url: str, access_key: str, secret_key: str) -> dict[str, str]:
    """Request an OAuth2 bearer token from SeaweedFS Iceberg REST when supported."""
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    form = urllib.parse.urlencode(
        {
            "grant_type": "client_credentials",
            "client_id": access_key,
            "client_secret": secret_key,
        }
    ).encode("utf-8")
    code, text = _http_request(
        f"{rest_url}/v1/oauth/tokens",
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        body=form,
        retries=3,
    )
    if code == 200 and text:
        try:
            token = json.loads(text).get("access_token")
            if token:
                headers["Authorization"] = f"Bearer {token}"
        except json.JSONDecodeError:
            pass
    return headers


def _verify_iceberg_rest_lifecycle(
    rest_url: str, warehouse: str, access_key: str, secret_key: str
) -> None:
    headers = _get_iceberg_headers(rest_url, access_key, secret_key)
    warehouse_q = urllib.parse.quote(f"s3://{warehouse}", safe="")
    code, body = _http_request(f"{rest_url}/v1/config?warehouse={warehouse_q}", headers=headers)
    if code != 200:
        raise RuntimeError(f"Iceberg REST /v1/config returned HTTP {code}: {body[:200]}")
    cfg: dict[str, Any] = json.loads(body)
    prefix = (
        cfg.get("overrides", {}).get("prefix")
        or cfg.get("defaults", {}).get("prefix")
        or ""
    ).strip("/")
    base = f"{rest_url}/v1/{prefix}" if prefix else f"{rest_url}/v1"

    ns = "amr_b1_smoke_ns"
    tbl = "smoke_tbl"

    _http_request(
        f"{base}/namespaces/{ns}/tables/{tbl}?purgeRequested=true",
        method="DELETE",
        headers=headers,
        retries=1,
    )
    _http_request(f"{base}/namespaces/{ns}", method="DELETE", headers=headers, retries=1)

    c_code, c_body = _http_request(
        f"{base}/namespaces",
        method="POST",
        headers=headers,
        body=json.dumps({"namespace": [ns], "properties": {}}).encode("utf-8"),
        retries=2,
    )
    if c_code not in {200, 201, 409}:
        raise RuntimeError(f"Create namespace failed (HTTP {c_code}): {c_body[:200]}")

    l_code, l_body = _http_request(f"{base}/namespaces", headers=headers, retries=2)
    if l_code != 200 or ns not in l_body:
        raise RuntimeError(f"List namespaces failed (HTTP {l_code}): {l_body[:200]}")

    table_payload = {
        "name": tbl,
        "schema": {
            "type": "struct",
            "schema-id": 0,
            "fields": [
                {"id": 1, "name": "country_iso3", "required": True, "type": "string"},
                {"id": 2, "name": "tested_n", "required": False, "type": "long"},
            ],
        },
        "properties": {"format-version": "2"},
    }
    t_code, t_body = _http_request(
        f"{base}/namespaces/{ns}/tables",
        method="POST",
        headers=headers,
        body=json.dumps(table_payload).encode("utf-8"),
        retries=2,
    )
    if t_code not in {200, 201}:
        raise RuntimeError(f"Create Iceberg table failed (HTTP {t_code}): {t_body[:200]}")

    lt_code, lt_body = _http_request(
        f"{base}/namespaces/{ns}/tables", headers=headers, retries=2
    )
    if lt_code != 200 or tbl not in lt_body:
        raise RuntimeError(f"List Iceberg tables failed (HTTP {lt_code}): {lt_body[:200]}")

    d_code, d_body = _http_request(
        f"{base}/namespaces/{ns}/tables/{tbl}?purgeRequested=true",
        method="DELETE",
        headers=headers,
        retries=2,
    )
    if d_code not in {200, 204}:
        raise RuntimeError(f"Drop Iceberg table failed (HTTP {d_code}): {d_body[:200]}")

    dn_code, dn_body = _http_request(
        f"{base}/namespaces/{ns}", method="DELETE", headers=headers, retries=2
    )
    if dn_code not in {200, 204}:
        raise RuntimeError(f"Drop namespace failed (HTTP {dn_code}): {dn_body[:200]}")

    print(
        f"PASS SeaweedFS Iceberg REST lifecycle verified at {rest_url} "
        f"(warehouse=s3://{warehouse}, create/list/drop {ns}.{tbl})"
    )


def main() -> int:
    s3_url = os.environ.get("SEAWEED_S3_ENDPOINT", "http://127.0.0.1:8333")
    master_url = os.environ.get("SEAWEED_MASTER_URL", "http://127.0.0.1:9333")
    rest_url = os.environ.get("SEAWEED_ICEBERG_REST_URI", "http://127.0.0.1:8181")
    warehouse = os.environ.get("SEAWEED_ICEBERG_BUCKET", "amr-iceberg")
    spark_key = os.environ.get("SEAWEED_SPARK_ACCESS_KEY", "amr_spark_key")
    spark_secret = os.environ.get("SEAWEED_SPARK_SECRET_KEY", "amr_spark_secret_change_me")
    api_key = os.environ.get("SEAWEED_API_ACCESS_KEY", "amr_api_key")
    api_secret = os.environ.get("SEAWEED_API_SECRET_KEY", "amr_api_secret_change_me")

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

    print("\n=== 2. SeaweedFS Master Probe ===")
    m_code, m_msg = _http_request(f"{master_url}/cluster/status")
    print(f"Master ({master_url}/cluster/status): status={m_code} body={m_msg[:120]}")
    if m_code != 200:
        print("FAIL: SeaweedFS Master did not return HTTP 200.", file=sys.stderr)
        return 1

    print("\n=== 3. SeaweedFS Least-Privilege S3 Smoke Test ===")
    import boto3
    from botocore.config import Config
    from botocore.exceptions import ClientError

    s3_writer = boto3.client(
        "s3",
        endpoint_url=s3_url,
        aws_access_key_id=spark_key,
        aws_secret_access_key=spark_secret,
        region_name="us-east-1",
        config=Config(s3={"addressing_style": "path"}),
    )
    s3_reader = boto3.client(
        "s3",
        endpoint_url=s3_url,
        aws_access_key_id=api_key,
        aws_secret_access_key=api_secret,
        region_name="us-east-1",
        config=Config(s3={"addressing_style": "path"}),
    )
    bucket = "amr-b1-smoke"
    s3_writer.put_object(Bucket=bucket, Key="health.txt", Body=b"seaweedfs-ok")
    body = s3_reader.get_object(Bucket=bucket, Key="health.txt")["Body"].read()
    assert body == b"seaweedfs-ok", f"Unexpected S3 object payload: {body!r}"
    # Verify read-only API identity cannot write
    try:
        s3_reader.put_object(Bucket=bucket, Key="forbidden.txt", Body=b"nope")
        print("FAIL: Read-only API identity unexpectedly succeeded in writing!", file=sys.stderr)
        return 1
    except ClientError:
        print("PASS Least-privilege IAM verified: amr_api_reader blocked from S3 PutObject")
    try:
        s3_reader.delete_object(Bucket=bucket, Key="health.txt")
        print("FAIL: Read-only API identity unexpectedly deleted an S3 object!", file=sys.stderr)
        return 1
    except ClientError:
        print("PASS Least-privilege IAM verified: amr_api_reader blocked from S3 DeleteObject")
    s3_writer.delete_object(Bucket=bucket, Key="health.txt")
    print(f"PASS SeaweedFS S3 write(spark)/read(api)/delete verified at {s3_url}")

    print("\n=== 4. SeaweedFS Iceberg REST Namespace + Table Lifecycle ===")
    try:
        _verify_iceberg_rest_lifecycle(rest_url, warehouse, spark_key, spark_secret)
    except Exception as exc:
        print(f"FAIL: Iceberg REST lifecycle check failed: {exc}", file=sys.stderr)
        return 1

    # Verify read-only API identity is blocked from creating Iceberg namespaces
    api_headers = _get_iceberg_headers(rest_url, api_key, api_secret)
    w_q = urllib.parse.quote(f"s3://{warehouse}", safe="")
    cfg_code, cfg_body = _http_request(
        f"{rest_url}/v1/config?warehouse={w_q}", headers=api_headers, retries=2
    )
    if cfg_code == 200:
        cfg = json.loads(cfg_body)
        prefix = (
            cfg.get("overrides", {}).get("prefix")
            or cfg.get("defaults", {}).get("prefix")
            or ""
        ).strip("/")
        base = f"{rest_url}/v1/{prefix}" if prefix else f"{rest_url}/v1"
        deny_code, _ = _http_request(
            f"{base}/namespaces",
            method="POST",
            headers=api_headers,
            body=json.dumps({"namespace": ["amr_forbidden_ns"], "properties": {}}).encode(
                "utf-8"
            ),
            retries=1,
        )
        if deny_code != 403:
            print(
                f"FAIL: amr_api_reader CreateNamespace expected 403, got {deny_code}",
                file=sys.stderr,
            )
            return 1
        print("PASS Least-privilege Iceberg verified: amr_api_reader blocked (HTTP 403)")

    # Verify Spark batch writer cannot escalate privileges via PutTableBucketPolicy
    from botocore.auth import SigV4Auth
    from botocore.awsrequest import AWSRequest
    from botocore.credentials import Credentials

    pol_body = json.dumps(
        {
            "tableBucketARN": f"arn:aws:s3tables:us-east-1:000000000000:bucket/{warehouse}",
            "resourcePolicy": json.dumps({"Version": "2012-10-17", "Statement": []}),
        }
    ).encode("utf-8")
    aws_req = AWSRequest(
        method="POST",
        url=s3_url.rstrip("/") + "/",
        data=pol_body,
        headers={
            "Content-Type": "application/x-amz-json-1.1",
            "X-Amz-Target": "S3Tables.PutTableBucketPolicy",
        },
    )
    SigV4Auth(Credentials(spark_key, spark_secret), "s3tables", "us-east-1").add_auth(aws_req)
    esc_code, _ = _http_request(
        s3_url.rstrip("/") + "/",
        method="POST",
        headers=dict(aws_req.headers.items()),
        body=pol_body,
        retries=1,
    )
    if esc_code not in {401, 403}:
        print(
            f"FAIL: amr_spark_writer PutTableBucketPolicy expected 403, got {esc_code}",
            file=sys.stderr,
        )
        return 1
    print(
        f"PASS Least-privilege Admin guard verified: amr_spark_writer blocked from "
        f"PutTableBucketPolicy (HTTP {esc_code})"
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
