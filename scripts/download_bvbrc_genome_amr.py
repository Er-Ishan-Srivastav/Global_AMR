#!/usr/bin/env python3
"""Acquire a reproducible public BV-BRC genome_amr snapshot as immutable JSONL.

The API's documented RQL limit operator supports offset pagination. This
extractor sorts by the collection's unique key (id), records every page, and
never silently truncates: --max-records is mandatory for execution and the
run fails if that cap is reached while another page exists.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

API_URL = "https://www.bv-brc.org/api/genome_amr/"
DEFAULT_FIELDS = (
    "id",
    "genome_id",
    "genome_name",
    "taxon_id",
    "antibiotic",
    "resistant_phenotype",
    "evidence",
    "source",
    "computational_method",
    "computational_method_performance",
    "computational_method_version",
    "laboratory_typing_method",
    "laboratory_typing_method_version",
    "laboratory_typing_platform",
    "measurement",
    "measurement_sign",
    "measurement_unit",
    "measurement_value",
    "testing_standard",
    "testing_standard_year",
    "pmid",
    "vendor",
    "date_inserted",
    "date_modified",
    "public",
)


def build_query(*, fields: tuple[str, ...], limit: int, start: int) -> str:
    """Build RQL while preserving operators and encoding field values safely."""
    if not 1 <= limit <= 25_000:
        raise ValueError("BV-BRC page limit must be between 1 and 25,000")
    if start < 0:
        raise ValueError("start must be non-negative")
    if not fields or any(not field.replace("_", "").isalnum() for field in fields):
        raise ValueError("fields must be non-empty simple field names")
    selection = ",".join(quote(field, safe="_") for field in fields)
    return f"eq(public,true)&select({selection})&sort(+id)&limit({limit},{start})&http_accept=application/json"


def parse_records(payload: Any) -> list[dict[str, Any]]:
    """Accept documented JSON array responses and common Solr-style envelopes."""
    if isinstance(payload, list):
        records = payload
    elif isinstance(payload, dict):
        records = payload.get("response", {}).get("docs")
        if records is None:
            records = payload.get("items")
        if records is None and isinstance(payload.get("data"), list):
            records = payload["data"]
    else:
        records = None
    if not isinstance(records, list):
        raise ValueError("Unexpected BV-BRC response: expected a JSON record array")
    if any(not isinstance(record, dict) for record in records):
        raise ValueError("BV-BRC response contains a non-object record")
    return records


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_page(client: httpx.Client, query: str, *, retries: int = 4) -> list[dict[str, Any]]:
    url = API_URL + "?" + query
    for attempt in range(retries):
        try:
            response = client.get(url)
            response.raise_for_status()
            return parse_records(response.json())
        except (httpx.HTTPError, ValueError):
            if attempt + 1 == retries:
                raise
            time.sleep(min(2**attempt, 15))
    raise RuntimeError("BV-BRC page retrieval exhausted retries")


def extract(
    output_dir: Path,
    *,
    snapshot_date: str,
    page_size: int,
    max_records: int,
    sample_only: bool = False,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = f"bvbrc_genome_amr_{snapshot_date.replace('-', '')}"
    output = output_dir / f"{stem}.jsonl"
    sidecar = output_dir / f"{stem}.metadata.json"
    if output.exists() or sidecar.exists():
        raise FileExistsError(f"Refusing to overwrite immutable snapshot: {output}")
    if max_records < 1:
        raise ValueError("max_records must be positive")
    fields = DEFAULT_FIELDS
    page_limit = min(page_size, 25_000)
    downloaded = 0
    page_count = 0
    first_page_count: int | None = None
    temporary = output.with_suffix(".jsonl.partial")
    if temporary.exists():
        raise FileExistsError(f"Partial file already exists; inspect before resuming: {temporary}")

    with httpx.Client(
        timeout=httpx.Timeout(120.0, connect=20.0),
        headers={"Accept": "application/json", "User-Agent": "Global-AMR-Demo/1.0"},
        follow_redirects=True,
    ) as client:
        try:
            with temporary.open("x", encoding="utf-8", newline="\n") as handle:
                while downloaded < max_records:
                    limit = min(page_limit, max_records - downloaded)
                    query = build_query(fields=fields, limit=limit, start=downloaded)
                    records = fetch_page(client, query)
                    page_count += 1
                    if first_page_count is None:
                        first_page_count = len(records)
                    if not records:
                        break
                    for record in records:
                        if not record.get("id"):
                            raise ValueError("BV-BRC genome_amr record is missing its unique id")
                        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
                    downloaded += len(records)
                    print(
                        f"BV-BRC page {page_count}: {len(records):,} rows; total {downloaded:,}",
                        flush=True,
                    )
                    if sample_only or len(records) < limit:
                        break
                    time.sleep(0.2)
                else:
                    if not sample_only:
                        # Reaching the cap is not proof that the upstream collection ended.
                        next_query = build_query(fields=("id",), limit=1, start=downloaded)
                        if fetch_page(client, next_query):
                            raise RuntimeError(
                                f"Reached --max-records={max_records:,}; data remains. "
                                "Increase the cap and rerun with a new snapshot date."
                            )
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

    if downloaded == 0:
        temporary.unlink(missing_ok=True)
        raise RuntimeError("BV-BRC returned zero genome_amr records; no snapshot written")
    if sample_only:
        temporary.unlink(missing_ok=True)
        return {
            "sample_rows": downloaded,
            "page_count": page_count,
            "source": API_URL,
            "fields": list(fields),
            "sample_only": True,
        }

    report = {
        "source_id": stem,
        "source_url": "https://www.bv-brc.org/api/doc/genome_amr",
        "api_endpoint": API_URL,
        "dataset": "genome_amr",
        "snapshot_date": snapshot_date,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "retrieval_method": "BV-BRC Data API RQL; offset pagination sorted by unique id",
        "page_size": page_limit,
        "page_count": page_count,
        "row_count": downloaded,
        "first_page_rows": first_page_count,
        "selected_fields": list(fields),
        "sort": "+id",
        "file": str(output),
        "bytes": temporary.stat().st_size,
        "sha256": sha256_file(temporary),
        "licence_note": (
            "Review BV-BRC data-use terms and upstream provenance before redistribution; "
            "do not assume all contributed records share one licence."
        ),
    }
    temporary.replace(output)
    sidecar.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw/bvbrc"))
    parser.add_argument(
        "--snapshot-date",
        default=datetime.now(timezone.utc).date().isoformat(),
        help="UTC snapshot label YYYY-MM-DD",
    )
    parser.add_argument("--page-size", type=int, default=5000)
    parser.add_argument(
        "--max-records",
        type=int,
        help="Hard extraction cap. Required with --execute; use 25000000 only after capacity review.",
    )
    parser.add_argument(
        "--sample-only", action="store_true", help="Fetch one small sample page; save nothing."
    )
    parser.add_argument("--execute", action="store_true", help="Actually write the raw snapshot.")
    args = parser.parse_args()
    if args.page_size < 1 or args.page_size > 25_000:
        parser.error("--page-size must be between 1 and 25,000")
    if args.sample_only and args.execute:
        parser.error("--sample-only and --execute are mutually exclusive")
    if not args.sample_only and not args.execute:
        parser.error("Choose --sample-only or --execute")
    if args.execute and args.max_records is None:
        parser.error("--max-records is mandatory with --execute")
    if args.max_records is not None and args.max_records < 1:
        parser.error("--max-records must be positive")
    try:
        datetime.strptime(args.snapshot_date, "%Y-%m-%d")
        report = extract(
            args.output_dir,
            snapshot_date=args.snapshot_date,
            page_size=args.page_size,
            max_records=args.max_records or args.page_size,
            sample_only=args.sample_only,
        )
    except Exception as exc:
        parser.exit(1, f"BV-BRC acquisition failed: {exc}\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
