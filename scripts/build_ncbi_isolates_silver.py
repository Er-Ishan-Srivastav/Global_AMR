"""Build local Silver tables from the NCBI Isolates Browser Bronze Parquet."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from amr_platform.ingestion.ncbi_isolates_browser import (
    build_ncbi_isolates_browser_silver,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Bronze NCBI Parquet")
    parser.add_argument(
        "--output-dir", type=Path, required=True, help="New Silver output directory"
    )
    parser.add_argument(
        "--source-release", required=True, help="Immutable source snapshot identifier"
    )
    parser.add_argument("--cohort-id", default="who-relevant-50k-phase0")
    parser.add_argument("--expected-isolates", type=int, default=50_000)
    args = parser.parse_args()

    result = build_ncbi_isolates_browser_silver(
        args.input,
        args.output_dir,
        source_release=args.source_release,
        cohort_id=args.cohort_id,
        expected_isolates=args.expected_isolates,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
