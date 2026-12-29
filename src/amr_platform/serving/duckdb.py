"""Read-only DuckDB 2.0.1 LTS query helper over local Gold Parquet, SeaweedFS, or Hugging Face."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from amr_platform.config import load_config, resolve_data_path

ALLOWED_GOLD_TABLES = frozenset(
    {
        # Wave 1 canonical 7 Gold marts
        "gold_clinical_glass",
        "gold_benchmark_earsnet",
        "gold_genomic_ncbi",
        "gold_gene_sharing",
        "gold_contig_cooccurrence",
        "gold_coverage_matrix",
        "gold_trend_reliability",
        # Phase 0 local Gold builder outputs
        "clinical_trend",
        "genomic_gene_summary",
        "data_coverage",
    }
)

_FORBIDDEN_SQL = re.compile(
    r"\b(insert|update|delete|drop|create|alter|copy|attach|detach|"
    r"install|load|pragma|call|export|import|set|replace|truncate)\b",
    re.IGNORECASE,
)


def _assert_safe_readonly_select(query: str) -> str:
    """Defense-in-depth validation for internal SELECT queries; never expose arbitrary SQL."""
    cleaned = query.strip()
    if not cleaned.upper().startswith("SELECT"):
        raise ValueError("Only read-only SELECT queries are permitted against Gold serving views.")
    if ";" in cleaned or "--" in cleaned or "/*" in cleaned:
        raise ValueError("Stacked SQL statements and SQL comments are forbidden.")
    if _FORBIDDEN_SQL.search(cleaned):
        raise ValueError("Mutating or administrative SQL keywords are forbidden.")
    return cleaned


def resolve_gold_uri(
    table_name: str,
    config: dict[str, Any] | None = None,
    gold_dir: str | Path | None = None,
) -> str:
    """Resolve an allowlisted Gold Parquet path for local, SeaweedFS, or hf:// serving."""
    if table_name not in ALLOWED_GOLD_TABLES:
        raise ValueError(f"Table '{table_name}' is not an allowlisted Gold serving relation.")

    cfg = config or load_config()
    backend = os.environ.get(
        "GOLD_STORAGE_BACKEND", cfg.get("serving", {}).get("storage_backend", "local")
    ).lower()

    if backend == "huggingface":
        repo = os.environ.get(
            "HF_DATASET_REPO", cfg.get("cloud", {}).get("dataset_repo", "")
        ).strip()
        prefix = cfg.get("cloud", {}).get("publish_prefix", "v1").strip("/")
        if not repo:
            raise RuntimeError("GOLD_STORAGE_BACKEND=huggingface requires HF_DATASET_REPO.")
        return f"hf://datasets/{repo}/{prefix}/{table_name}.parquet"

    if backend == "seaweedfs":
        bucket = cfg.get("lakehouse", {}).get("warehouse_bucket", "amr-iceberg")
        return f"s3://{bucket}/gold/{table_name}.parquet"

    base_dir = Path(gold_dir).resolve() if gold_dir is not None else resolve_data_path(
        cfg, "gold"
    ).resolve()
    target = (base_dir / f"{table_name}.parquet").resolve()
    if base_dir not in target.parents:
        raise ValueError("Resolved Gold Parquet path escaped configured gold directory.")
    return str(target)


def _configure_backend(
    connection: Any, backend: str, allowed_local_dir: Path | None = None
) -> None:
    connection.execute("SET allow_community_extensions = false;")
    if backend == "huggingface":
        connection.execute("INSTALL httpfs; LOAD httpfs;")
        connection.execute("SET disabled_filesystems = 'LocalFileSystem';")
        token = os.environ.get("HF_TOKEN", "").strip()
        if token:
            connection.execute(
                "CREATE SECRET IF NOT EXISTS hf_auth (TYPE huggingface, TOKEN ?);",
                [token],
            )
    elif backend == "seaweedfs":
        connection.execute("INSTALL httpfs; LOAD httpfs;")
        connection.execute("SET disabled_filesystems = 'LocalFileSystem';")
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
    elif allowed_local_dir is not None:
        escaped_dir = allowed_local_dir.resolve().as_posix().replace("'", "''")
        connection.execute(f"SET allowed_directories = ['{escaped_dir}'];")


def query_allowlisted_gold(
    table_name: str,
    *,
    limit: int = 200,
    config: dict[str, Any] | None = None,
    gold_dir: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Run a fixed, parameterized read-only query against one allowlisted Gold Parquet table."""
    if not 1 <= limit <= 2000:
        raise ValueError("limit must be between 1 and 2000.")

    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError(
            "DuckDB is not installed. Run `uv pip install -r requirements.txt`."
        ) from exc

    cfg = config or load_config()
    backend = os.environ.get(
        "GOLD_STORAGE_BACKEND", cfg.get("serving", {}).get("storage_backend", "local")
    ).lower()
    uri = resolve_gold_uri(table_name, config=cfg, gold_dir=gold_dir)

    local_root: Path | None = None
    if backend == "local":
        target = Path(uri)
        if not target.is_file():
            return []
        local_root = target.parent

    memory_limit = os.environ.get(
        "AMR_DUCKDB_MEMORY_LIMIT",
        cfg.get("serving", {}).get("duckdb_memory_limit", "2GB"),
    )
    with duckdb.connect(
        database=":memory:",
        read_only=False,
        config={"memory_limit": str(memory_limit)},
    ) as connection:
        _configure_backend(connection, backend, allowed_local_dir=local_root)
        frame = connection.execute(
            "SELECT * FROM read_parquet(?) LIMIT ?", [uri, limit]
        ).fetchdf()
    return frame.to_dict(orient="records")


def query_gold(
    query: str,
    gold_dir: str | Path | None = None,
    parameters: list[Any] | None = None,
):
    """Run a guarded internal SELECT query over curated Gold outputs."""
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError(
            "DuckDB is not installed. Run `uv pip install -r requirements.txt`."
        ) from exc

    cleaned = _assert_safe_readonly_select(query)

    config = load_config()
    backend = os.environ.get(
        "GOLD_STORAGE_BACKEND", config.get("serving", {}).get("storage_backend", "local")
    ).lower()

    local_root: Path | None = None
    if backend == "local":
        root = Path(gold_dir) if gold_dir is not None else resolve_data_path(config, "gold")
        local_root = root.resolve()
        if not local_root.exists():
            raise FileNotFoundError(f"Gold directory does not exist: {local_root}")

    memory_limit = os.environ.get(
        "AMR_DUCKDB_MEMORY_LIMIT",
        config.get("serving", {}).get("duckdb_memory_limit", "2GB"),
    )
    with duckdb.connect(
        database=":memory:",
        read_only=False,
        config={"memory_limit": str(memory_limit)},
    ) as connection:
        _configure_backend(connection, backend, allowed_local_dir=local_root)
        return connection.execute(cleaned, parameters or []).fetchdf()
