#!/usr/bin/env python3
"""Run local Phase-0 checks without starting paid or optional infrastructure."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    commands = [
        ("Ruff", [sys.executable, "-m", "ruff", "check", "."]),
        ("Unit and contract tests", [sys.executable, "-m", "pytest", "-q"]),
        ("Fixture contracts", [sys.executable, "scripts/validate_contracts.py"]),
    ]
    failed = False
    for label, command in commands:
        print(f"\n== {label} ==")
        result = subprocess.run(command, cwd=ROOT, check=False)
        if result.returncode:
            failed = True
            print(f"FAIL: {label} (exit {result.returncode})")
        else:
            print(f"PASS: {label}")
    print("\nOptional local tooling:")
    for executable in ("docker", "node", "npm"):
        print(
            f"  {executable}: {shutil.which(executable) or 'not installed (not required for Python pipeline)'}"
        )
    print(
        "\nThis preflight does not certify live-source semantics, Iceberg, deployment, or production readiness."
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
