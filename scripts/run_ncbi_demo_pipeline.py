#!/usr/bin/env python3
"""Run the scalable local NCBI Raw -> Bronze -> Silver -> Gold -> DQ demo pipeline."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--isolates",
        type=Path,
        default=ROOT / "data" / "raw" / "ncbi" / "ncbi_isolates_20261230.parquet",
    )
    parser.add_argument(
        "--ast",
        type=Path,
        default=ROOT / "data" / "raw" / "ncbi" / "ncbi_ast_20261230.parquet",
    )
    parser.add_argument("--source-release", default="2026-12-30")
    parser.add_argument(
        "--bronze-dir", type=Path, default=ROOT / "data" / "bronze" / "ncbi_20261230"
    )
    parser.add_argument(
        "--silver-dir", type=Path, default=ROOT / "data" / "silver" / "ncbi_20261230"
    )
    parser.add_argument("--gold-dir", type=Path, default=ROOT / "data" / "gold")
    parser.add_argument("--memory-limit", default="2GB")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument(
        "--allow-overwrite",
        action="store_true",
        help="Explicitly allow replacing previously built derived Bronze/Silver/Gold outputs.",
    )
    args = parser.parse_args()

    for item in (str(ROOT), str(ROOT / "src")):
        if item not in sys.path:
            sys.path.insert(0, item)

    from amr_platform.transforms.ncbi_medallion import run_ncbi_medallion

    result = run_ncbi_medallion(
        isolates_raw=args.isolates,
        ast_raw=args.ast,
        bronze_dir=args.bronze_dir,
        silver_dir=args.silver_dir,
        gold_dir=args.gold_dir,
        source_release=args.source_release,
        memory_limit=args.memory_limit,
        threads=args.threads,
        allow_overwrite=args.allow_overwrite,
    )
    print(json.dumps(result["scorecard"], indent=2))
    print("\nGold tables built:")
    for name, count in sorted(result["gold_tables"].items()):
        print(f"  {name}: {count:,} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
