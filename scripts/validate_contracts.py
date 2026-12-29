#!/usr/bin/env python3
"""Validate shared JSONL contract fixtures and source-shaped sample CSV files."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    for item in (str(ROOT), str(ROOT / "src")):
        if item not in sys.path:
            sys.path.insert(0, item)
    from amr_platform.contract_validation import validate_all_contract_fixtures

    try:
        checks = validate_all_contract_fixtures(ROOT)
    except Exception as exc:
        print(f"CONTRACT VALIDATION FAILED: {exc}", file=sys.stderr)
        return 1
    for check in checks:
        print(f"PASS {check}")
    print(f"Validated {len(checks)} contract fixture groups.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
