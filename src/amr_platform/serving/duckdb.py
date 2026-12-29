"""Read-only DuckDB 2.0.1 LTS query helper over allowlisted Gold Parquet tables only.

Arbitrary SQL execution is intentionally omitted from the serving layer. All serving
queries run fixed, parameterized SELECTs against allowlisted Gold relations.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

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

ALLOWED_FILTER_COLUMNS = frozenset(
    {
        "country_iso3",
        "country_code",
        "country_name",
        "year",
        "organism_id",
        "organism_name",
        "pathogen",
        "antibiotic_class",
        "antimicrobial",
        "gene_symbol",
        "source_name",
    }
)

_DEFAULT_DEV_KEYS = frozenset(
    {
        "amr_local_key",
        "amr_local_admin_key",
        "amr_spark_key",
        "amr_api_key",
        "amr_local_secret_change_me",
        "amr_local_admin_secret_change_me",
        "amr_spark_secret_change_me",
        "amr_api_secret_change_me",
    }
)
_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "seaweedfs", "::1"})


def validate_s3_credentials(access_key: str, secret_key: str, endpoint: str) -> None:
    """Reject placeholder/default local credentials outside local development environments."""
    env_mode = os.environ.get("AMR_ENV", "local").strip().casefold()
    parsed = urlparse(endpoint if "://" in endpoint else f"http://{endpoint}")
    host = (parsed.hostname or "").casefold()
    is_local_host = host in _LOCAL_HOSTS

    is_default = (
        access_key in _DEFAULT_DEV_KEYS
        or secret_key in _DEFAULT_DEV_KEYS
        or secret_key.endswith("_change_me")
    )
    if is_default and (env_mode != "local" or not is_local_host):
        raise RuntimeError(
            "Default development SeaweedFS/S3 credentials are forbidden outside AMR_ENV=local "
            f"loopback/Docker endpoints (env={env_mode!r}, endpoint={endpoint!r})."
        )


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

    base_dir = (
        Path(gold_dir).resolve()
        if gold_dir is not None
        else resolve_data_path(cfg, "gold").resolve()
    )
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
        raw_endpoint = os.environ.get("SEAWEED_S3_ENDPOINT", "http://127.0.0.1:8333")
        access_key = os.environ.get("SEAWEED_API_ACCESS_KEY", "amr_api_key")
        secret_key = os.environ.get("SEAWEED_API_SECRET_KEY", "amr_api_secret_change_me")
        validate_s3_credentials(access_key, secret_key, raw_endpoint)
        endpoint = raw_endpoint.replace("http://", "").replace("https://", "")
        use_ssl = raw_endpoint.lower().startswith("https://")
        connection.execute(
            f"""
            CREATE SECRET IF NOT EXISTS seaweed_s3 (
                TYPE s3,
                KEY_ID ?,
                SECRET ?,
                ENDPOINT ?,
                URL_STYLE 'path',
                USE_SSL {"true" if use_ssl else "false"}
            );
            """,
            [access_key, secret_key, endpoint],
        )
    elif allowed_local_dir is not None:
        escaped_dir = allowed_local_dir.resolve().as_posix().replace("'", "''")
        connection.execute(f"SET allowed_directories = ['{escaped_dir}'];")


def query_allowlisted_gold(
    table_name: str,
    *,
    limit: int = 200,
    filters: dict[str, Any] | None = None,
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
        if target.is_symlink():
            raise ValueError(f"Refusing to read symlinked Gold artifact: {target.name}")
        if not target.is_file():
            return []
        local_root = target.parent

    clauses: list[str] = []
    params: list[Any] = [uri]
    for col, val in (filters or {}).items():
        if val is None or val == "":
            continue
        if col not in ALLOWED_FILTER_COLUMNS:
            raise ValueError(f"Filter column '{col}' is not allowlisted.")
        clauses.append(f'"{col}" = ?')
        params.append(val)
    where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)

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
            f"SELECT * FROM read_parquet(?){where_sql} LIMIT ?", params
        ).fetchdf()
    return frame.to_dict(orient="records")
