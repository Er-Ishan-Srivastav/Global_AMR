#!/usr/bin/env python3
"""Validate and publish approved Gold artifacts and provenance to Cloudflare R2."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_SUFFIXES = {".parquet", ".csv", ".json", ".jsonl"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--allow-synthetic",
        action="store_true",
        help="Explicitly permit publishing synthetic fixtures; normally prohibited.",
    )
    args = parser.parse_args()

    for item in (str(ROOT), str(ROOT / "src")):
        if item not in sys.path:
            sys.path.insert(0, item)

    from amr_platform.config import load_config, resolve_data_path
    from amr_platform.contract_validation import validate_all_contract_fixtures

    config = load_config(args.config)
    checks = validate_all_contract_fixtures(ROOT)
    gold_dir = resolve_data_path(config, "gold")
    gold_dir.mkdir(parents=True, exist_ok=True)
    data_mode = os.environ.get("DATA_MODE", "mock").casefold()
    if data_mode == "mock" and not args.dry_run and not args.allow_synthetic:
        raise SystemExit(
            "Refusing to publish synthetic fixtures. Use DATA_MODE=real after validation, "
            "or explicitly pass --allow-synthetic for a controlled test bucket."
        )

    root = gold_dir.resolve()
    artifacts = sorted(
        path for path in root.rglob("*") if path.is_file() and path.suffix.lower() in ALLOWED_SUFFIXES
    )
    manifest = ROOT / "docs" / "source_manifest.csv"
    release = {
        "published_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "data_mode": data_mode,
        "validated_contract_groups": len(checks),
        "target_bucket": os.environ.get("R2_BUCKET", config["cloud"]["bucket"]),
        "publish_prefix": config["cloud"]["publish_prefix"],
        "artifacts": [
            {
                "path": path.relative_to(root).as_posix(),
                "sha256": sha256_file(path),
                "size_bytes": path.stat().st_size,
            }
            for path in artifacts
        ],
    }
    metadata_path = root / "release_metadata.json"
    metadata_path.write_text(json.dumps(release, indent=2) + "\n", encoding="utf-8")

    endpoint = os.environ.get("R2_ENDPOINT", "").strip()
    account_id = os.environ.get("R2_ACCOUNT_ID", "").strip()
    endpoint = endpoint or (
        f"https://{account_id}.r2.cloudflarestorage.com" if account_id else ""
    )
    access_key = os.environ.get("R2_ACCESS_KEY_ID", "").strip()
    secret_key = os.environ.get("R2_SECRET_ACCESS_KEY", "").strip()
    bucket = release["target_bucket"]
    prefix = str(release["publish_prefix"]).strip("/")

    if args.dry_run:
        print(
            f"[DRY-RUN] {len(checks)} contract groups validated; "
            f"{len(artifacts)} Gold files discovered; metadata={metadata_path}"
        )
        return 0
    if not all((endpoint, access_key, secret_key)):
        raise SystemExit("R2 credentials missing. Configure R2_ACCOUNT_ID, R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY.")

    import boto3

    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name="auto",
    )
    upload_paths = artifacts + ([manifest] if manifest.is_file() else []) + [metadata_path]
    uploaded = 0
    for path in upload_paths:
        relative = path.relative_to(root).as_posix() if path.is_relative_to(root) else path.name
        key = f"{prefix}/{relative}"
        client.upload_file(str(path), bucket, key)
        uploaded += 1
    print(f"Published {uploaded} artifacts to r2://{bucket}/{prefix}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
