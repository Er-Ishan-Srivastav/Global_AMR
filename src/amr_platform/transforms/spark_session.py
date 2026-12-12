"""Shared Spark session factory with memory and shuffle settings from local.yaml."""
from __future__ import annotations

from typing import Any

from pyspark.sql import SparkSession

from amr_platform.config import load_config


def create_spark(config: dict[str, Any] | None = None) -> SparkSession:
    runtime_config = config or load_config()
    spark_config = runtime_config.get("spark", {})
    builder = (
        SparkSession.builder.appName(spark_config.get("app_name", "global-amr-surveillance-mvp"))
        .master(spark_config.get("master", "local[*]"))
        .config("spark.sql.shuffle.partitions", str(spark_config.get("shuffle_partitions", 4)))
        .config("spark.driver.memory", spark_config.get("spark.driver.memory", "4g"))
    )
    return builder.getOrCreate()
