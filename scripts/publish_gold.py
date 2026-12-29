#!/usr/bin/env python3
"""Create a fail-closed, checksum-manifested Gold release; Hugging Face upload is optional."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_EXTENSIONS = {".parquet", ".csv", ".json", ".jsonl"}
PUBLIC_GOLD_ALLOWLIST = frozenset(
    {
        # Canonical Wave 1 Gold marts
        "gold_clinical_glass.parquet",
        "gold_benchmark_earsnet.parquet",
        "gold_genomic_ncbi.parquet",
        "gold_gene_sharing.parquet",
        "gold_contig_cooccurrence.parquet",
        "gold_coverage_matrix.parquet",
        "gold_trend_reliability.parquet",
        # Phase 0 Gold builder marts
        "clinical_trend.parquet",
        "genomic_gene_summary.parquet",
        "data_coverage.parquet",
        # Approved quality scorecard
        "dq_scorecard.json",
    }
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validate_contracts() -> list[str]:
    for item in (str(ROOT), str(ROOT / "src")):
        if item not in sys.path:
            sys.path.insert(0, item)
    from amr_platform.contract_validation import validate_all_contract_fixtures

    return validate_all_contract_fixtures(ROOT)


def _inspect_parquet(path: Path, *, block_synthetic: bool) -> None:
    import pyarrow.parquet as pq

    pf = pq.ParquetFile(path)
    meta = pf.schema_arrow.metadata or {}
    status = meta.get(b"data_status", b"").decode("utf-8", errors="replace").strip().casefold()
    source = meta.get(b"data_source", b"").decode("utf-8", errors="replace").strip().casefold()
    if block_synthetic and (status == "synthetic" or "synthetic" in source or "mock" in source):
        raise ValueError(f"Synthetic/mock Parquet metadata detected in {path.name}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold-dir", type=Path, default=ROOT / "data" / "gold")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data" / "releases")
    parser.add_argument("--target", choices=("local", "huggingface"), default="local")
    parser.add_argument("--hf-repo", default=os.environ.get("HF_DATASET_REPO", ""))
    parser.add_argument("--hf-prefix", default="")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--allow-synthetic", action="store_true")
    args = parser.parse_args()

    gold = args.gold_dir.resolve()
    if not gold.is_dir():
        parser.error(f"Gold directory does not exist: {gold}")
    data_mode = os.environ.get("DATA_MODE", "mock").casefold()
    if args.target == "huggingface" and data_mode == "mock":
        parser.error("Refusing to publish synthetic Gold data to Hugging Face Datasets.")
    if data_mode == "mock" and not args.allow_synthetic:
        parser.error(
            "Synthetic Gold is blocked. Pass --allow-synthetic for an isolated local test release."
        )
    try:
        contract_checks = _validate_contracts()
    except Exception as exc:
        parser.error(f"Fail-closed contract gate failed: {exc}")

    candidate_files = sorted(
        path
        for path in gold.rglob("*")
        if path.is_file()
        and path.suffix.lower() in ALLOWED_EXTENSIONS
        and path.name not in {"release_metadata.json", "source_manifest.csv"}
    )
    if args.target == "huggingface":
        disallowed = [p.name for p in candidate_files if p.name not in PUBLIC_GOLD_ALLOWLIST]
        if disallowed:
            parser.error(
                "Refusing to publish non-allowlisted files to Hugging Face: "
                + ", ".join(sorted(set(disallowed)))
            )
    files = candidate_files
    if not files:
        parser.error(f"No eligible Gold artifacts found in {gold}")

    block_synthetic = args.target == "huggingface" or not args.allow_synthetic
    for path in files:
        if path.suffix.lower() == ".parquet":
            try:
                _inspect_parquet(path, block_synthetic=block_synthetic)
            except Exception as exc:
                parser.error(f"Parquet gate failed for {path}: {exc}")

    entries = [
        {
            "path": path.relative_to(gold).as_posix(),
            "sha256": sha256_file(path),
            "size_bytes": path.stat().st_size,
        }
        for path in files
    ]
    hf_repo = args.hf_repo.strip()
    hf_token = os.environ.get("HF_TOKEN", "").strip()
    if args.target == "huggingface":
        missing = []
        if not hf_repo:
            missing.append("HF_DATASET_REPO / --hf-repo")
        if not hf_token:
            missing.append("HF_TOKEN")
        if missing:
            parser.error("Hugging Face target selected but missing: " + ", ".join(missing))

    release_id = dt.datetime.now(dt.timezone.utc).strftime("gold-%Y%m%dT%H%M%SZ")
    hf_prefix = (args.hf_prefix or release_id).strip("/")
    output = args.output_dir.resolve() / release_id
    metadata = {
        "release_id": release_id,
        "created_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "data_mode": data_mode,
        "storage_target": args.target,
        "huggingface_repo": hf_repo if args.target == "huggingface" else None,
        "huggingface_prefix": hf_prefix if args.target == "huggingface" else None,
        "validated_contract_groups": len(contract_checks),
        "source_gold_directory": str(gold),
        "artifacts": entries,
        "synthetic_data_warning": (
            "Synthetic fixtures only; not real surveillance evidence."
            if data_mode == "mock"
            else None
        ),
    }
    if args.dry_run:
        dest = f"hf://datasets/{hf_repo}/{hf_prefix}" if args.target == "huggingface" else output
        print(
            f"[DRY RUN] {len(files)} artifacts & {len(contract_checks)} contract groups "
            f"validated; destination would be {dest}"
        )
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
        if args.target == "huggingface":
            from huggingface_hub import HfApi

            api = HfApi(token=hf_token)
            api.upload_folder(
                folder_path=str(output),
                path_in_repo=hf_prefix,
                repo_id=hf_repo,
                repo_type="dataset",
                commit_message=f"Publish verified Gold release {release_id}",
            )
        print(f"Release created: {output}")
        print(f"Artifacts: {len(files)}; target: {args.target}")
        return 0
    except Exception:
        shutil.rmtree(output, ignore_errors=True)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
