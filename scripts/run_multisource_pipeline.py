#!/usr/bin/env python3
"""Integrate ECDC EARS-Net, WHO GHO AMR/AMC, BV-BRC FTPS, and CARD/ARO into local Gold marts."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    for item in (str(ROOT), str(ROOT / "src")):
        if item not in sys.path:
            sys.path.insert(0, item)

    from amr_platform.transforms.multisource_medallion import run_multisource_integration

    summary = run_multisource_integration()
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
