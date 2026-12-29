"""Read-only DuckDB 2.0.1 LTS query helper over local Gold Parquet, SeaweedFS, or Hugging Face."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from amr_platform.config import load_config, resolve_data_path

ALLOWED_GOLD_TABLES = frozenset(
    {
        "gold_clinical_glass",
        "gold_benchmark_earsnet",
        "gold_genomic_ncbi",
        "gold_gene_sharing",
        "gold_contig_cooccurrence",
        "gold_coverage_matrix",
        "gold_trend_reliability",
    }
)


def resolve_gold_uri(table_name: str, config: dict[str, Any] | None = None) -> str:
    """Resolve an allowlisted Gold Parquet path for local, SeaweedFS, or hf:// serving."""
    if table_name not in ALLOWED_GOLD_TABLES:
        raise ValueError(f"Table '{table_name}' is not an allowlisted Gold serving relation.")

    cfg = config or load_config()
    backend = os.environ.get(
        "GOLD_STORAGE_BACKEND", cfg.get("serving", {}).get("storage_backend", "local")
    ).lower()

    if backend == "huggingface":
        repo = os.environ.get("HF_DATASET_REPO", cfg.get("cloud", {}).get("dataset_repo", "")).strip()
        prefix = cfg.get("cloud", {}).get("publish_prefix", "v1").strip("/")
        if not repo:
            raise RuntimeError("GOLD_STORAGE_BACKEND=huggingface requires HF_DATASET_REPO.")
        return f"hf://datasets/{repo}/{prefix}/{table_name}.parquet"

    if backend == "seaweedfs":
        bucket = cfg.get("lakehouse", {}).get("warehouse_bucket", "amr-iceberg")
        return f"s3://{bucket}/gold/{table_name}.parquet"

    gold_dir = resolve_data_path(cfg, "gold").resolve()
    return str(gold_dir / f"{table_name}.parquet")


def _configure_remote_backend(connection: Any, backend: str) -> None:
    if backend == "huggingface":
        connection.execute("INSTALL httpfs; LOAD httpfs;")
        token = os.environ.get("HF_TOKEN", "").strip()
        if token:
            connection.execute(
                "CREATE SECRET IF NOT EXISTS hf_auth (TYPE huggingface, TOKEN ?);",
                [token],
            )
    elif backend == "seaweedfs":
        connection.execute("INSTALL httpfs; LOAD httpfs;")
        endpoint = os.environ.get("SEAWEED_S3_ENDPOINT", "http://localhost:8333").replace(
            "http://", ""
        )
        connection.execute(
            """
            CREATE SECRET IF NOT EXISTS seaweed_s3 (
                TYPE s3,
                KEY_ID ?,
                SECRET ?,
                ENDPOINT ?,
                URL_STYLE 'path',
                USE_SSL false
            );
            """,
            [
                os.environ.get("AWS_ACCESS_KEY_ID", "amr_local_key"),
                os.environ.get("AWS_SECRET_ACCESS_KEY", "amr_local_secret_change_me"),
                endpoint,
            ],
        )


def query_gold(
    query: str,
    gold_dir: str | Path | None = None,
    parameters: list[Any] | None = None,
):
    """Run an analytical SELECT query over curated Gold outputs."""
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError(
            "DuckDB is not installed. Run `uv pip install -r requirements.txt`."
        ) from exc

    cleaned = query.strip()
    if not cleaned.upper().startswith("SELECT"):
        raise ValueError("Only read-only SELECT queries are permitted against Gold serving views.")

    config = load_config()
    backend = os.environ.get(
        "GOLD_STORAGE_BACKEND", config.get("serving", {}).get("storage_backend", "local")
    ).lower()

    if backend == "local":
        root = Path(gold_dir) if gold_dir is not None else resolve_data_path(config, "gold")
        if not root.resolve().exists():
            raise FileNotFoundError(f"Gold directory does not exist: {root.resolve()}")

    memory_limit = os.environ.get(
        "AMR_DUCKDB_MEMORY_LIMIT",
        config.get("serving", {}).get("duckdb_memory_limit", "2GB"),
    )
    with duckdb.connect(
        database=":memory:",
        read_only=False,
        config={"memory_limit": str(memory_limit)},
    ) as connection:
        _configure_remote_backend(connection, backend)
        return connection.execute(cleaned, parameters or []).fetchdf()
