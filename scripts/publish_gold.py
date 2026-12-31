#!/usr/bin/env python3
"""Create a fail-closed, checksum-manifested Gold release; Hugging Face upload is optional.

Publication policy for real releases (DATA_MODE != 'mock' or target == 'huggingface'):
- Requires data/gold/multisource_dq_scorecard.json (version 2.0-audit-remediated).
- Requires passed == True, checks_passed == checks_total, empty failed_checks, and all
  mandatory DQ checks present and passing.
- Enforces scorecard freshness (age <= max_age_hours, built_at_utc >= latest Parquet mtime,
  and exact SHA-256 binding to every published Gold Parquet mart, manifest, and Silver reports).
- Requires every published Parquet artifact to carry data_status='source', non-empty
  data_source, and non-empty source_release.
- Never allows --allow-synthetic to bypass real-data quality gates; synthetic releases are
  restricted to isolated local DATA_MODE=mock runs.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import shutil
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

SCRIPTS_DIR = str(ROOT / "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)
from run_multisource_dq import (  # noqa: E402
    MANDATORY_DQ_CHECKS,
    SCORECARD_MAX_AGE_HOURS,
    SCORECARD_VERSION,
)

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
        "gold_india_icmr_summary.parquet",
        "gold_india_icmr_historical.parquet",
        "gold_microbigge_element_summary.parquet",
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
DEFAULT_SCORECARD_NAME = "multisource_dq_scorecard.json"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _parse_utc_iso(value: str) -> dt.datetime:
    cleaned = value.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    parsed = dt.datetime.fromisoformat(cleaned)
    if parsed.tzinfo is None:
        raise ValueError(f"Timestamp must include UTC timezone offset: {value!r}")
    return parsed.astimezone(dt.timezone.utc)


def _validate_contracts() -> list[str]:
    for item in (str(ROOT), str(ROOT / "src")):
        if item not in sys.path:
            sys.path.insert(0, item)
    from amr_platform.contract_validation import validate_all_contract_fixtures

    return validate_all_contract_fixtures(ROOT)


def _inspect_parquet(
    path: Path,
    *,
    block_synthetic: bool,
    require_real_provenance: bool,
) -> dict[str, str]:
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
    if require_real_provenance:
        if status != "source":
            raise ValueError(
                f"Parquet artifact {path.name} must carry data_status='source' (got {status!r})"
            )
        if not release:
            raise ValueError(f"Parquet artifact {path.name} is missing non-empty source_release")
        if not source:
            raise ValueError(f"Parquet artifact {path.name} is missing non-empty data_source")
    return {"data_source": source, "source_release": release, "data_status": status}


def validate_dq_scorecard(
    gold_root: Path,
    validated_pairs: list[tuple[str, Path]],
    *,
    max_age_hours: float = SCORECARD_MAX_AGE_HOURS,
    manifest_path: Path | None = None,
    silver_root: Path | None = None,
    now_utc: dt.datetime | None = None,
) -> dict[str, Any]:
    """Fail-closed validation of multisource_dq_scorecard.json before publishing."""
    scorecard_path = gold_root / DEFAULT_SCORECARD_NAME
    if not scorecard_path.is_file():
        raise ValueError(
            f"Missing required DQ scorecard: {DEFAULT_SCORECARD_NAME}. "
            "Run scripts/run_multisource_dq.py before publishing."
        )
    try:
        card = json.loads(scorecard_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"Malformed JSON in {DEFAULT_SCORECARD_NAME}: {exc}") from exc
    if not isinstance(card, dict):
        raise ValueError(f"{DEFAULT_SCORECARD_NAME} must be a JSON object")

    version = card.get("scorecard_version")
    if version != SCORECARD_VERSION:
        raise ValueError(
            f"Unsupported scorecard_version {version!r}; expected {SCORECARD_VERSION!r}"
        )
    if card.get("passed") is not True:
        raise ValueError(f"DQ scorecard did not pass (passed={card.get('passed')!r})")

    checks_passed = card.get("checks_passed")
    checks_total = card.get("checks_total")
    if (
        isinstance(checks_passed, bool)
        or isinstance(checks_total, bool)
        or not isinstance(checks_passed, int)
        or not isinstance(checks_total, int)
        or checks_total <= 0
        or checks_passed != checks_total
    ):
        raise ValueError(
            f"DQ scorecard counts invalid or failing: checks_passed={checks_passed!r}, "
            f"checks_total={checks_total!r}"
        )

    failed_checks = card.get("failed_checks")
    if not isinstance(failed_checks, list) or len(failed_checks) != 0:
        raise ValueError(f"DQ scorecard has non-empty failed_checks: {failed_checks!r}")

    checks = card.get("checks")
    if not isinstance(checks, list) or len(checks) != checks_total:
        raise ValueError("DQ scorecard checks array is missing or length != checks_total")

    failing_entries = [
        c.get("name") for c in checks if not isinstance(c, dict) or c.get("passed") is not True
    ]
    if failing_entries:
        raise ValueError(f"DQ scorecard contains failing check entries: {failing_entries}")

    name_counts = Counter(c.get("name") for c in checks if isinstance(c.get("name"), str))
    missing_mandatory = sorted(name for name in MANDATORY_DQ_CHECKS if name_counts[name] == 0)
    if missing_mandatory:
        raise ValueError(
            f"DQ scorecard is missing mandatory check(s): {', '.join(missing_mandatory)}"
        )
    duplicate_mandatory = sorted(name for name in MANDATORY_DQ_CHECKS if name_counts[name] > 1)
    if duplicate_mandatory:
        raise ValueError(
            f"DQ scorecard contains duplicate mandatory check(s): {', '.join(duplicate_mandatory)}"
        )

    built_raw = card.get("built_at_utc")
    if not isinstance(built_raw, str) or not built_raw.strip():
        raise ValueError("DQ scorecard is missing built_at_utc timestamp")
    try:
        built_at = _parse_utc_iso(built_raw)
    except ValueError as exc:
        raise ValueError(f"Invalid built_at_utc in DQ scorecard: {exc}") from exc

    now = now_utc or dt.datetime.now(dt.timezone.utc)
    if max_age_hours <= 0:
        raise ValueError("max_age_hours must be positive")
    if (built_at - now).total_seconds() > 300:
        raise ValueError(f"DQ scorecard built_at_utc is in the future: {built_raw}")
    age_hours = (now - built_at).total_seconds() / 3600.0
    if age_hours > max_age_hours:
        raise ValueError(
            f"DQ scorecard is stale ({age_hours:.1f}h old > max {max_age_hours}h policy). "
            "Re-run scripts/run_multisource_dq.py."
        )

    hash_map = card.get("gold_artifact_sha256")
    if not isinstance(hash_map, dict):
        raise ValueError("DQ scorecard is missing gold_artifact_sha256 binding map")

    # Verify every published Parquet artifact is bound to the scorecard and not newer than it
    for rel_path, fpath in validated_pairs:
        if fpath.suffix.lower() != ".parquet":
            continue
        mtime_utc = dt.datetime.fromtimestamp(fpath.stat().st_mtime, tz=dt.timezone.utc)
        # Allow 2-second filesystem granularity slack
        if (mtime_utc - built_at).total_seconds() > 2.0:
            raise ValueError(
                f"DQ scorecard is stale relative to modified Parquet artifact {rel_path}"
            )
        expected_hash = hash_map.get(rel_path)
        if not isinstance(expected_hash, str) or not expected_hash:
            raise ValueError(
                f"Gold Parquet artifact {rel_path} is not bound in scorecard gold_artifact_sha256"
            )
        actual_hash = sha256_file(fpath)
        if actual_hash != expected_hash:
            raise ValueError(
                f"DQ scorecard SHA-256 mismatch for {rel_path}: artifact changed after DQ run"
            )

    if manifest_path is not None:
        if not manifest_path.is_file():
            raise ValueError(f"Required source manifest is missing: {manifest_path}")
        expected_manifest_sha = card.get("manifest_sha256")
        if not isinstance(expected_manifest_sha, str) or not expected_manifest_sha:
            raise ValueError("DQ scorecard is missing manifest_sha256 binding")
        actual_manifest_sha = sha256_file(manifest_path)
        if actual_manifest_sha != expected_manifest_sha:
            raise ValueError("DQ scorecard manifest_sha256 does not match current source manifest")

    if silver_root is not None:
        silver_hashes = card.get("silver_report_sha256")
        if not isinstance(silver_hashes, dict) or not silver_hashes:
            raise ValueError("DQ scorecard is missing silver_report_sha256 binding")
        for rel_rep, expected_sha in silver_hashes.items():
            rp = silver_root / rel_rep
            if not rp.is_file():
                raise ValueError(f"Bound Silver report is missing: {rel_rep}")
            if sha256_file(rp) != expected_sha:
                raise ValueError(f"Silver report changed after DQ run: {rel_rep}")

    return {
        "scorecard_version": version,
        "pipeline_run_id": card.get("pipeline_run_id"),
        "built_at_utc": built_raw,
        "checks_passed": checks_passed,
        "checks_total": checks_total,
        "manifest_sha256": card.get("manifest_sha256"),
        "freshness_max_age_hours": max_age_hours,
        "skipped_optional_sources": card.get("skipped_optional_sources", []),
    }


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
    parser.add_argument("--max-scorecard-age-hours", type=float, default=SCORECARD_MAX_AGE_HOURS)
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
    if args.target == "huggingface" and args.allow_synthetic:
        parser.error("--allow-synthetic is forbidden for Hugging Face releases.")
    if data_mode != "mock" and args.allow_synthetic:
        parser.error(
            "--allow-synthetic cannot be used with non-mock DATA_MODE; "
            "it must never bypass real-data quality gates."
        )
    if data_mode == "mock" and not args.allow_synthetic:
        parser.error(
            "Synthetic Gold is blocked. Pass --allow-synthetic for an isolated local test release."
        )

    is_real_release = data_mode != "mock" or args.target == "huggingface"

    try:
        contract_checks = _validate_contracts()
    except Exception as exc:
        parser.error(f"Fail-closed contract gate failed: {exc}")

    try:
        validated_pairs = _collect_validated_artifacts(
            gold, target=args.target, allow_synthetic=(args.allow_synthetic and not is_real_release)
        )
    except ValueError as exc:
        parser.error(str(exc))

    if not validated_pairs:
        parser.error(f"No eligible allowlisted Gold artifacts found in {gold}")

    source_releases: dict[str, dict[str, str]] = {}
    for rel_path, path in validated_pairs:
        if path.suffix.lower() == ".parquet":
            try:
                source_releases[rel_path] = _inspect_parquet(
                    path,
                    block_synthetic=is_real_release,
                    require_real_provenance=is_real_release,
                )
            except Exception as exc:
                parser.error(f"Parquet gate failed for {rel_path}: {exc}")

    dq_summary: dict[str, Any] | None = None
    if is_real_release:
        is_repo_gold = gold == (ROOT / "data" / "gold").resolve()
        try:
            dq_summary = validate_dq_scorecard(
                gold,
                validated_pairs,
                max_age_hours=args.max_scorecard_age_hours,
                manifest_path=(ROOT / "docs" / "source_manifest.csv") if is_repo_gold else None,
                silver_root=(ROOT / "data" / "silver") if is_repo_gold else None,
            )
        except ValueError as exc:
            parser.error(f"Fail-closed DQ scorecard gate failed: {exc}")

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

    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    release_id = f"gold-{stamp}" if is_real_release else f"gold-synthetic-isolated-{stamp}"
    hf_prefix = (args.hf_prefix or release_id).strip("/")
    output = args.output_dir.resolve() / release_id
    metadata: dict[str, Any] = {
        "release_id": release_id,
        "created_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "data_mode": data_mode,
        "synthetic_isolated": not is_real_release,
        "storage_target": args.target,
        "huggingface_repo": hf_repo if args.target == "huggingface" else None,
        "huggingface_prefix": hf_prefix if args.target == "huggingface" else None,
        "validated_contract_groups": len(contract_checks),
        "dq_scorecard_validation": dq_summary,
        "source_releases": source_releases,
        "provenance_manifest_sources": _read_provenance_summary(
            ROOT / "docs" / "source_manifest.csv"
        ),
        "artifacts": entries,
        "synthetic_data_warning": (
            "Synthetic fixtures only; isolated local test release, not real surveillance evidence."
            if not is_real_release
            else None
        ),
    }
    if args.dry_run:
        dest = f"hf://datasets/{hf_repo}/{hf_prefix}" if args.target == "huggingface" else output
        dq_note = (
            f"; DQ {dq_summary['checks_passed']}/{dq_summary['checks_total']} verified"
            if dq_summary
            else "; synthetic isolated local release"
        )
        print(
            f"[DRY RUN] {len(validated_pairs)} artifacts & {len(contract_checks)} contract groups "
            f"validated{dq_note}; destination would be {dest}"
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
