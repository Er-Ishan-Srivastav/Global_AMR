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
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

# Unified relative-path allowlist enforced for BOTH local and Hugging Face releases
ALLOWED_GOLD_RELATIVE_PATHS = frozenset(
    {
        # Canonical Wave 1 Gold marts
        "gold_clinical_glass.parquet",
        "gold_benchmark_earsnet.parquet",
        "gold_genomic_ncbi.parquet",
        "gold_gene_sharing.parquet",
        "gold_contig_cooccurrence.parquet",
        "gold_coverage_matrix.parquet",
        "gold_trend_reliability.parquet",
        # Demo real multi-source Gold marts
        "gold_ncbi_ast_summary.parquet",
        "gold_ncbi_ast_annual.parquet",
        "gold_geo_summary.parquet",
        "gold_organism_summary.parquet",
        "gold_who_gho_amr.parquet",
        "gold_who_gho_amc.parquet",
        "gold_glass_amr_sample.parquet",
        "gold_glass_amu_atc4.parquet",
        "gold_glass_amu_aware.parquet",
        "gold_glass_amu_context.parquet",
        "gold_bvbrc_amr_summary.parquet",
        "gold_card_aro_summary.parquet",
        # Phase 0 Gold builder marts
        "clinical_trend.parquet",
        "genomic_gene_summary.parquet",
        "data_coverage.parquet",
        # Approved quality scorecards
        "dq_scorecard.json",
        "multisource_scorecard.json",
        "multisource_dq_scorecard.json",
    }
)
SYNTHETIC_LOCAL_ONLY_PATHS = frozenset({"gold_feat_country_year.csv"})
IGNORED_METADATA_FILES = frozenset({"release_metadata.json", "source_manifest.csv"})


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


def _inspect_parquet(path: Path, *, block_synthetic: bool) -> dict[str, str]:
    import pyarrow.parquet as pq

    pf = pq.ParquetFile(path)
    if len(pf.schema_arrow.names) == 0:
        raise ValueError(f"Parquet artifact {path.name} has an empty schema")
    meta = pf.schema_arrow.metadata or {}
    status = meta.get(b"data_status", b"").decode("utf-8", errors="replace").strip()
    source = meta.get(b"data_source", b"").decode("utf-8", errors="replace").strip()
    release = meta.get(b"source_release", b"").decode("utf-8", errors="replace").strip()
    if block_synthetic and (
        status.casefold() == "synthetic"
        or "synthetic" in source.casefold()
        or "mock" in source.casefold()
        or "synthetic" in release.casefold()
    ):
        raise ValueError(f"Synthetic/mock Parquet metadata detected in {path.name}")
    return {"data_source": source, "source_release": release, "data_status": status}


def _read_provenance_summary(manifest_path: Path) -> list[dict[str, str]]:
    if not manifest_path.is_file():
        return []
    summary: list[dict[str, str]] = []
    with manifest_path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if not row.get("source_id"):
                continue
            summary.append(
                {
                    "source_id": row.get("source_id", ""),
                    "release_version": row.get("release_version", ""),
                    "licence": row.get("licence", ""),
                    "sha256": row.get("sha256", ""),
                }
            )
    return summary


def _collect_validated_artifacts(
    gold_root: Path, *, target: str, allow_synthetic: bool
) -> list[tuple[str, Path]]:
    """Walk gold_root strictly: reject symlinks, traversal, and any non-allowlisted relpath."""
    if gold_root.is_symlink():
        raise ValueError("Refusing symlinked gold directory")

    allowed = set(ALLOWED_GOLD_RELATIVE_PATHS)
    if target == "local" and allow_synthetic:
        allowed |= SYNTHETIC_LOCAL_ONLY_PATHS

    collected: list[tuple[str, Path]] = []
    disallowed: list[str] = []

    for root_str, dirnames, filenames in os.walk(gold_root, followlinks=False):
        cur_dir = Path(root_str)
        for dname in dirnames:
            dpath = cur_dir / dname
            if dpath.is_symlink():
                raise ValueError(f"Refusing symlinked directory inside gold root: {dname}")
        for fname in filenames:
            fpath = cur_dir / fname
            if fpath.is_symlink():
                raise ValueError(f"Refusing symlinked file inside gold root: {fname}")
            resolved = fpath.resolve(strict=True)
            if gold_root not in resolved.parents:
                raise ValueError(f"Artifact path escapes gold directory: {fname}")
            rel_path = resolved.relative_to(gold_root).as_posix()
            if rel_path in IGNORED_METADATA_FILES:
                continue
            if rel_path not in allowed:
                disallowed.append(rel_path)
                continue
            collected.append((rel_path, resolved))

    if disallowed:
        raise ValueError(
            "Refusing to publish non-allowlisted artifact path(s): " + ", ".join(sorted(disallowed))
        )
    return sorted(collected, key=lambda item: item[0])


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

    if args.gold_dir.is_symlink():
        parser.error("Gold directory cannot be a symlink.")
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

    try:
        validated_pairs = _collect_validated_artifacts(
            gold, target=args.target, allow_synthetic=args.allow_synthetic
        )
    except ValueError as exc:
        parser.error(str(exc))

    if not validated_pairs:
        parser.error(f"No eligible allowlisted Gold artifacts found in {gold}")

    block_synthetic = args.target == "huggingface" or not args.allow_synthetic
    source_releases: dict[str, dict[str, str]] = {}
    for rel_path, path in validated_pairs:
        if path.suffix.lower() == ".parquet":
            try:
                source_releases[rel_path] = _inspect_parquet(path, block_synthetic=block_synthetic)
            except Exception as exc:
                parser.error(f"Parquet gate failed for {rel_path}: {exc}")

    entries = [
        {
            "path": rel_path,
            "sha256": sha256_file(path),
            "size_bytes": path.stat().st_size,
        }
        for rel_path, path in validated_pairs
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
    metadata: dict[str, Any] = {
        "release_id": release_id,
        "created_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "data_mode": data_mode,
        "storage_target": args.target,
        "huggingface_repo": hf_repo if args.target == "huggingface" else None,
        "huggingface_prefix": hf_prefix if args.target == "huggingface" else None,
        "validated_contract_groups": len(contract_checks),
        "source_releases": source_releases,
        "provenance_manifest_sources": _read_provenance_summary(
            ROOT / "docs" / "source_manifest.csv"
        ),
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
            f"[DRY RUN] {len(validated_pairs)} artifacts & {len(contract_checks)} contract groups "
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
        for rel_path, source in validated_pairs:
            destination = output / rel_path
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
        print(f"Artifacts: {len(validated_pairs)}; target: {args.target}")
        return 0
    except Exception:
        shutil.rmtree(output, ignore_errors=True)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
