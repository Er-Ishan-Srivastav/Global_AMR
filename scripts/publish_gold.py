#!/usr/bin/env python3
"""Create a local, checksum-manifested Gold release; R2 upload is optional."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {".parquet", ".csv", ".json", ".jsonl"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold-dir", type=Path, default=ROOT / "data" / "gold")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data" / "releases")
    parser.add_argument("--target", choices=("local", "r2"), default="local")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--allow-synthetic", action="store_true")
    args = parser.parse_args()

    gold = args.gold_dir.resolve()
    if not gold.is_dir():
        parser.error(f"Gold directory does not exist: {gold}")
    data_mode = os.environ.get("DATA_MODE", "mock").casefold()
    if data_mode == "mock" and not args.allow_synthetic:
        parser.error("Synthetic Gold is blocked. Pass --allow-synthetic for an isolated test release.")
    files = sorted(path for path in gold.rglob("*")
                   if path.is_file() and path.suffix.lower() in ALLOWED
                   and path.name not in {"release_metadata.json", "source_manifest.csv"})
    if not files:
        parser.error(f"No eligible Gold artifacts found in {gold}")
    for path in files:
        if path.suffix.lower() == ".parquet":
            try:
                import pyarrow.parquet as pq
                pq.read_metadata(path)
            except Exception as exc:
                parser.error(f"Unreadable Parquet artifact {path}: {exc}")
    entries = [{
        "path": path.relative_to(gold).as_posix(),
        "sha256": sha256_file(path),
        "size_bytes": path.stat().st_size,
    } for path in files]
    if args.target == "r2":
        required = ("R2_ENDPOINT", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
        missing = [key for key in required if not os.environ.get(key)]
        if missing:
            parser.error("R2 target selected but missing: " + ", ".join(missing))
    release_id = dt.datetime.now(dt.timezone.utc).strftime("gold-%Y%m%dT%H%M%SZ")
    output = args.output_dir.resolve() / release_id
    metadata = {
        "release_id": release_id,
        "created_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "data_mode": data_mode,
        "storage_target": args.target,
        "source_gold_directory": str(gold),
        "artifacts": entries,
        "synthetic_data_warning": (
            "Synthetic fixtures only; not real surveillance evidence."
            if data_mode == "mock" else None
        ),
    }
    if args.dry_run:
        print(f"[DRY RUN] {len(files)} artifacts validated; destination would be {output}")
        print("No directories, manifests or metadata were written.")
        return 0
    if output.exists():
        raise SystemExit(f"Refusing to overwrite existing release: {output}")
    output.mkdir(parents=True, exist_ok=False)
    try:
        manifest = output / "source_manifest.csv"
        with manifest.open("x", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=("path", "sha256", "size_bytes"))
            writer.writeheader()
            writer.writerows(entries)
        (output / "release_metadata.json").write_text(
            json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
        )
        for source in files:
            destination = output / source.relative_to(gold)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
        if args.target == "r2":
            import boto3
            client = boto3.client(
                "s3", endpoint_url=os.environ["R2_ENDPOINT"],
                aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
                aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                region_name="auto",
            )
            for source in output.rglob("*"):
                if source.is_file():
                    client.upload_file(
                        str(source), os.environ["R2_BUCKET"],
                        f"{release_id}/{source.relative_to(output).as_posix()}",
                    )
        print(f"Release created: {output}")
        print(f"Artifacts: {len(files)}; target: {args.target}")
        return 0
    except Exception:
        shutil.rmtree(output, ignore_errors=True)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
