#!/usr/bin/env python3
"""Fail fast unless the local runtime is Python 3.11 and Eclipse Temurin JDK 17."""
from __future__ import annotations

import subprocess
import sys


def main() -> int:
    if sys.version_info[:3] != (3, 11, 18):
        print(
            f"Python 3.11.18 is required; found {sys.version.split()[0]}. "
            "Use the pinned .python-version or the Docker Compose environment.",
            file=sys.stderr,
        )
        return 1
    try:
        result = subprocess.run(
            ["java", "-XshowSettings:properties", "-version"],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        print("Java not found. Install Eclipse Temurin JDK 17.", file=sys.stderr)
        return 1
    output = result.stdout + result.stderr
    major_ok = "java.specification.version = 17" in output or 'version "17' in output
    vendor_ok = "Eclipse Adoptium" in output or "Temurin" in output
    if result.returncode != 0 or not major_ok or not vendor_ok:
        print(
            "Eclipse Temurin JDK 17 is required. Detected Java details:\n" + output,
            file=sys.stderr,
        )
        return 1
    print(f"Environment OK: Python {sys.version.split()[0]} + Eclipse Temurin JDK 17")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
