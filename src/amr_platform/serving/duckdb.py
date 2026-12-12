"""DuckDB query helper for curated Gold Parquet outputs."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from amr_platform.config import load_config, resolve_data_path


def query_gold(
    query: str,
    gold_dir: str | Path | None = None,
    parameters: list[Any] | None = None,
):
    """Run a read-only analytical query over curated Gold Parquet files.

    When ``gold_dir`` is omitted, the path is resolved from ``config/local.yaml``.
    The application should only pass queries against curated Gold/model outputs.
    """
    try:
        import duckdb
    except ImportError as exc:  # pragma: no cover - environment error
        raise RuntimeError(
            "DuckDB is not installed. Run `pip install -r requirements.txt`."
        ) from exc

    config = load_config()
    root = Path(gold_dir) if gold_dir is not None else resolve_data_path(config, "gold")
    if not root.is_absolute():
        root = root.resolve()
    if not root.exists():
        raise FileNotFoundError(f"Gold directory does not exist: {root}")

    memory_limit = os.environ.get(
        "AMR_DUCKDB_MEMORY_LIMIT",
        config.get("serving", {}).get("duckdb_memory_limit", "2GB"),
    )
    with duckdb.connect(
        database=":memory:",
        read_only=False,
        config={"memory_limit": str(memory_limit)},
    ) as connection:
        return connection.execute(query, parameters or []).fetchdf()
