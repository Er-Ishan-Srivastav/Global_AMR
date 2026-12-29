#!/usr/bin/env python3
"""Attach a least-privilege S3 Tables bucket policy on SeaweedFS for Spark and API identities.

Runs as a one-shot admin operation (uses SEAWEED_ADMIN_ACCESS_KEY / SEAWEED_ADMIN_SECRET_KEY)
so long-lived application identities (`amr_spark_writer`, `amr_api_reader`) never hold global
Admin privileges while still allowing Spark to manage Iceberg namespaces and tables inside
`amr-iceberg`.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any

from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.credentials import Credentials

SPARK_ACTIONS = [
    "s3tables:GetTableBucket",
    "s3tables:CreateNamespace",
    "s3tables:GetNamespace",
    "s3tables:ListNamespaces",
    "s3tables:DeleteNamespace",
    "s3tables:CreateTable",
    "s3tables:GetTable",
    "s3tables:ListTables",
    "s3tables:DeleteTable",
    "s3tables:RenameTable",
    "s3tables:UpdateTable",
    "s3tables:CommitTable",
    "s3tables:GetTableMetadataLocation",
    "s3tables:UpdateTableMetadataLocation",
    "s3tables:PutTableMetadata",
    "s3tables:GetTableData",
    "s3tables:PutTableData",
    "s3tables:DeleteTableData",
    "s3tables:GetTableMaintenanceConfiguration",
    "s3tables:PutTableMaintenanceConfiguration",
    "s3tables:GetTableMaintenanceJobStatus",
]

API_READONLY_ACTIONS = [
    "s3tables:GetTableBucket",
    "s3tables:GetNamespace",
    "s3tables:ListNamespaces",
    "s3tables:GetTable",
    "s3tables:ListTables",
    "s3tables:GetTableMetadataLocation",
    "s3tables:GetTableData",
]


def _sigv4_s3tables_post(
    endpoint: str,
    target: str,
    payload: dict[str, Any],
    *,
    access_key: str,
    secret_key: str,
    region: str = "us-east-1",
) -> tuple[int, str]:
    body = json.dumps(payload).encode("utf-8")
    url = endpoint.rstrip("/") + "/"
    headers = {
        "Content-Type": "application/x-amz-json-1.1",
        "X-Amz-Target": target,
    }
    aws_req = AWSRequest(method="POST", url=url, data=body, headers=headers)
    creds = Credentials(access_key=access_key, secret_key=secret_key)
    SigV4Auth(creds, "s3tables", region).add_auth(aws_req)
    req = urllib.request.Request(
        url, data=body, headers=dict(aws_req.headers.items()), method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")


def main() -> int:
    s3_url = os.environ.get("SEAWEED_S3_ENDPOINT", "http://127.0.0.1:8333")
    bucket = os.environ.get("SEAWEED_ICEBERG_BUCKET", "amr-iceberg")
    admin_key = os.environ.get("SEAWEED_ADMIN_ACCESS_KEY", "amr_local_admin_key")
    admin_secret = os.environ.get(
        "SEAWEED_ADMIN_SECRET_KEY", "amr_local_admin_secret_change_me"
    )
    spark_principal = os.environ.get("SEAWEED_SPARK_PRINCIPAL", "amr_spark_writer")
    api_principal = os.environ.get("SEAWEED_API_PRINCIPAL", "amr_api_reader")

    code, text = _sigv4_s3tables_post(
        s3_url,
        "S3Tables.ListTableBuckets",
        {},
        access_key=admin_key,
        secret_key=admin_secret,
    )
    if code != 200:
        print(f"FAIL: ListTableBuckets returned HTTP {code}: {text[:300]}", file=sys.stderr)
        return 1

    buckets = json.loads(text).get("tableBuckets", [])
    bucket_arn = next(
        (b.get("arn") for b in buckets if b.get("name") == bucket and b.get("arn")),
        None,
    )
    if not bucket_arn:
        print(
            f"FAIL: Table bucket '{bucket}' not found in ListTableBuckets: {buckets}",
            file=sys.stderr,
        )
        return 1

    policy_doc = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "AllowSparkWriterTableOps",
                "Effect": "Allow",
                "Principal": [spark_principal],
                "Action": SPARK_ACTIONS,
                "Resource": "*",
            },
            {
                "Sid": "AllowApiReaderTableReads",
                "Effect": "Allow",
                "Principal": [api_principal],
                "Action": API_READONLY_ACTIONS,
                "Resource": "*",
            },
        ],
    }

    p_code, p_text = _sigv4_s3tables_post(
        s3_url,
        "S3Tables.PutTableBucketPolicy",
        {
            "tableBucketARN": bucket_arn,
            "resourcePolicy": json.dumps(policy_doc),
        },
        access_key=admin_key,
        secret_key=admin_secret,
    )
    if p_code not in {200, 204}:
        print(
            f"FAIL: PutTableBucketPolicy returned HTTP {p_code}: {p_text[:300]}",
            file=sys.stderr,
        )
        return 1

    print(
        f"PASS Attached least-privilege S3 Tables policy to {bucket_arn} "
        f"(writer={spark_principal}, reader={api_principal})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
