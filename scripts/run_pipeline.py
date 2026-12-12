"""Pipeline entrypoint scaffold with a deterministic, contract-validated mock path."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

STAGES = {"mock", "bronze", "silver", "gold", "models", "all"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=None)
    parser.add_argument("--mode", choices=["mock", "real"], default="mock")
    parser.add_argument("--stage", choices=sorted(STAGES), default="all")
    args = parser.parse_args()

    for item in (str(ROOT), str(ROOT / "src")):
        if item not in sys.path:
            sys.path.insert(0, item)
    from amr_platform.config import load_config, resolve_data_path
    from amr_platform.contract_validation import validate_all_contract_fixtures
    from scripts.generate_mock_data import CLASSES, COUNTRIES, ORGANISMS, generate

    try:
        config = load_config(args.config)
    except (FileNotFoundError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2

    for key in ("raw", "staged", "bronze", "silver", "gold", "quarantine"):
        resolve_data_path(config, key).mkdir(parents=True, exist_ok=True)

    if args.stage == "mock" or args.mode == "mock":
        try:
            checks = validate_all_contract_fixtures(ROOT)
        except Exception as exc:
            print(f"Mock pipeline blocked by contract validation: {exc}", file=sys.stderr)
            return 1
        output = resolve_data_path(config, "mock_gold_fixture")
        row_count = generate(output, seed=42)
        expected = len(COUNTRIES) * len(ORGANISMS) * len(CLASSES) * 9
        if row_count != expected:
            print(
                f"Unexpected synthetic row count: {row_count} (expected {expected})",
                file=sys.stderr,
            )
            return 1
        print(f"Validated {len(checks)} contract fixture groups.")
        print(f"Generated {row_count} deterministic synthetic Gold-feature rows: {output}")
        print("Synthetic fixtures only; no real surveillance data was processed.")
        return 0

    print(
        "Real pipeline stages remain integration hooks until P2-P5 implement and register "
        "the source adapters and transformations.",
        file=sys.stderr,
    )
    print("No real data processing was executed.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
