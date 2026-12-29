"""Shared Spark 3.5 session factory supporting local Parquet fallback and SeaweedFS Iceberg REST."""
from __future__ import annotations

import os
from typing import Any

from pyspark.sql import SparkSession

from amr_platform.config import load_config
from amr_platform.serving.duckdb import validate_s3_credentials


def create_spark(config: dict[str, Any] | None = None) -> SparkSession:
    runtime_config = config or load_config()
    spark_cfg = runtime_config.get("spark", {})
    lakehouse_cfg = runtime_config.get("lakehouse", {})

    mode = os.environ.get(
        "AMR_SPARK_STORAGE_MODE", spark_cfg.get("storage_mode", "parquet_local")
    )
    builder = (
        SparkSession.builder.appName(spark_cfg.get("app_name", "global-amr-data-hub"))
        .master(spark_cfg.get("master", "local[*]"))
        .config("spark.sql.shuffle.partitions", str(spark_cfg.get("shuffle_partitions", 4)))
        .config("spark.driver.memory", spark_cfg.get("spark.driver.memory", "3g"))
    )

    if mode == "iceberg_seaweedfs":
        s3_endpoint = os.environ.get(
            "SEAWEED_S3_ENDPOINT", lakehouse_cfg.get("s3_endpoint", "http://127.0.0.1:8333")
        )
        rest_uri = os.environ.get(
            "SEAWEED_ICEBERG_REST_URI",
            lakehouse_cfg.get("iceberg_rest_uri", "http://127.0.0.1:8181"),
        )
        warehouse_bucket = os.environ.get(
            "SEAWEED_ICEBERG_BUCKET", lakehouse_cfg.get("warehouse_bucket", "amr-iceberg")
        )
        catalog = lakehouse_cfg.get("catalog_name", "lakehouse")
        access_key = os.environ.get(
            "SEAWEED_SPARK_ACCESS_KEY", os.environ.get("AWS_ACCESS_KEY_ID", "amr_spark_key")
        )
        secret_key = os.environ.get(
            "SEAWEED_SPARK_SECRET_KEY",
            os.environ.get("AWS_SECRET_ACCESS_KEY", "amr_spark_secret_change_me"),
        )
        validate_s3_credentials(access_key, secret_key, s3_endpoint)
        os.environ.setdefault("AWS_REGION", "us-east-1")

        builder = (
            builder.config("spark.jars.ivy", "/tmp/.ivy2")
            .config(
                "spark.jars.packages",
                "org.apache.iceberg:iceberg-spark-runtime-3.5_2.12:1.6.1,"
                "org.apache.iceberg:iceberg-aws-bundle:1.6.1,"
                "org.apache.hadoop:hadoop-aws:3.3.4",
            )
            .config(
                "spark.sql.extensions",
                "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions",
            )
            .config(f"spark.sql.catalog.{catalog}", "org.apache.iceberg.spark.SparkCatalog")
            .config(f"spark.sql.catalog.{catalog}.type", "rest")
            .config(f"spark.sql.catalog.{catalog}.uri", rest_uri)
            .config(
                f"spark.sql.catalog.{catalog}.credential", f"{access_key}:{secret_key}"
            )
            .config(
                f"spark.sql.catalog.{catalog}.oauth2-server-uri",
                f"{rest_uri.rstrip('/')}/v1/oauth/tokens",
            )
            .config(f"spark.sql.catalog.{catalog}.warehouse", f"s3://{warehouse_bucket}")
            .config(f"spark.sql.catalog.{catalog}.io-impl", "org.apache.iceberg.aws.s3.S3FileIO")
            .config(f"spark.sql.catalog.{catalog}.s3.endpoint", s3_endpoint)
            .config(f"spark.sql.catalog.{catalog}.s3.access-key-id", access_key)
            .config(f"spark.sql.catalog.{catalog}.s3.secret-access-key", secret_key)
            .config(f"spark.sql.catalog.{catalog}.s3.path-style-access", "true")
            .config(f"spark.sql.catalog.{catalog}.client.region", "us-east-1")
            .config("spark.hadoop.fs.s3a.endpoint", s3_endpoint)
            .config("spark.hadoop.fs.s3a.access.key", access_key)
            .config("spark.hadoop.fs.s3a.secret.key", secret_key)
            .config("spark.hadoop.fs.s3a.path.style.access", "true")
            .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false")
        )

    return builder.getOrCreate()
