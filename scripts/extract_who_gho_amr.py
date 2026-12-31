#!/usr/bin/env python3
"""Download official WHO GHO OData AMR, GLASS-AMC, and WHO-GASP indicators (no login required).

Stores immutable CSV snapshots + metadata sidecar with SHA-256 checksums under data/raw/glass/.
Does not modify or blend clinical AMR prevalence with antimicrobial consumption (AMC) domains.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

ODATA_BASE = "https://ghoapi.azureedge.net/api"

AMR_INDICATORS = (
    "AMR_INFECT_ECOLI",
    "AMR_INFECT_MRSA",
    "AMR_GI_001",
    "AMR_GI_002",
    "AMR_GI_003",
    "GASP_ISOLATESDSR_PROPORTION",
    "GASP_ISOLATESTESTED_NUMBER",
    "GASPRSESC",
    "GASPTIESC",
)

AMC_INDICATORS = (
    "GLASSAMC_TC",
    "GLASSAMC_AWARE",
    "GLASSAMC_GPW13_T4B",
)

COLUMNS = (
    "indicator_code",
    "spatial_dim_type",
    "spatial_dim",
    "parent_location_code",
    "parent_location",
    "time_dim",
    "dim1_type",
    "dim1",
    "dim2_type",
    "dim2",
    "numeric_value",
    "low",
    "high",
    "value",
    "comments",
    "date_updated",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_indicator(client: httpx.Client, code: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    url: str | None = f"{ODATA_BASE}/{code}"
    while url:
        resp = client.get(url)
        resp.raise_for_status()
        payload = resp.json()
        rows.extend(payload.get("value", []))
        url = payload.get("@odata.nextLink")
    return rows


def write_domain_csv(
    client: httpx.Client,
    indicators: tuple[str, ...],
    output_path: Path,
    sidecar_path: Path,
    *,
    domain: str,
    snapshot_date: str,
) -> dict[str, Any]:
    if output_path.exists() or sidecar_path.exists():
        raise FileExistsError(f"Refusing to overwrite immutable WHO GHO snapshot: {output_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = output_path.with_suffix(".tmp.csv")
    counts: dict[str, int] = {}
    total = 0

    try:
        with tmp.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS)
            writer.writeheader()
            for code in indicators:
                data = fetch_indicator(client, code)
                counts[code] = len(data)
                for rec in data:
                    writer.writerow(
                        {
                            "indicator_code": code,
                            "spatial_dim_type": rec.get("SpatialDimType"),
                            "spatial_dim": rec.get("SpatialDim"),
                            "parent_location_code": rec.get("ParentLocationCode"),
                            "parent_location": rec.get("ParentLocation"),
                            "time_dim": rec.get("TimeDim"),
                            "dim1_type": rec.get("Dim1Type"),
                            "dim1": rec.get("Dim1"),
                            "dim2_type": rec.get("Dim2Type"),
                            "dim2": rec.get("Dim2"),
                            "numeric_value": rec.get("NumericValue"),
                            "low": rec.get("Low"),
                            "high": rec.get("High"),
                            "value": rec.get("Value"),
                            "comments": rec.get("Comments"),
                            "date_updated": rec.get("Date"),
                        }
                    )
                    total += 1
        tmp.replace(output_path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise

    meta = {
        "source_id": output_path.stem,
        "domain": domain,
        "source_url": f"{ODATA_BASE}/Indicator",
        "snapshot_date": snapshot_date,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "indicators": counts,
        "row_count": total,
        "bytes": output_path.stat().st_size,
        "sha256": sha256_file(output_path),
        "licence_note": (
            "WHO Global Health Observatory (GHO) OData API public data; confirm verbatim WHO "
            "terms of use at https://www.who.int/about/policies/publishing/data-policy before redistribution."
        ),
    }
    sidecar_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw/glass"))
    parser.add_argument("--snapshot-date", default=datetime.now(timezone.utc).date().isoformat())
    args = parser.parse_args()
    stamp = args.snapshot_date.replace("-", "")

    with httpx.Client(timeout=60.0, follow_redirects=True) as client:
        amr_meta = write_domain_csv(
            client,
            AMR_INDICATORS,
            args.output_dir / f"who_gho_amr_{stamp}.csv",
            args.output_dir / f"who_gho_amr_{stamp}.metadata.json",
            domain="WHO_GHO_AMR",
            snapshot_date=args.snapshot_date,
        )
        amc_meta = write_domain_csv(
            client,
            AMC_INDICATORS,
            args.output_dir / f"who_gho_amc_{stamp}.csv",
            args.output_dir / f"who_gho_amc_{stamp}.metadata.json",
            domain="WHO_GHO_AMC",
            snapshot_date=args.snapshot_date,
        )
    print(json.dumps({"amr": amr_meta, "amc": amc_meta}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
