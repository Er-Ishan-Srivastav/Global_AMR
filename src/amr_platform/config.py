"""Shared configuration loading and path resolution for all application entrypoints."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "local.yaml"


def load_config(config_path: str | Path | None = None) -> dict[str, Any]:
    """Load local YAML configuration; AMR_CONFIG can select an alternate file."""
    configured_path = config_path or os.environ.get("AMR_CONFIG") or DEFAULT_CONFIG
    path = Path(configured_path)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    if not path.is_file():
        raise FileNotFoundError(f"Configuration file not found: {path}")
    with path.open(encoding="utf-8") as handle:
        config = yaml.safe_load(handle) or {}
    if not isinstance(config, dict):
        raise ValueError(f"Configuration root must be a mapping: {path}")
    for section in ("paths", "spark", "pilot_filters", "serving", "optional"):
        if not isinstance(config.get(section, {}), dict):
            raise ValueError(f"Configuration section '{section}' must be a mapping")
    return config


def resolve_data_path(config: dict[str, Any], key: str) -> Path:
    """Resolve a configured data path, applying supported environment overrides."""
    paths = config.get("paths", {})
    if key not in paths:
        raise KeyError(f"Unknown configured data path: {key}")

    if key == "gold" and os.environ.get("AMR_GOLD_DIR"):
        candidate = Path(os.environ["AMR_GOLD_DIR"])
        return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate

    root_value = os.environ.get("AMR_DATA_DIR", paths.get("data_root", "data"))
    root = Path(root_value)
    if not root.is_absolute():
        root = PROJECT_ROOT / root

    value = Path(paths[key])
    if value.is_absolute():
        return value
    return root / value
