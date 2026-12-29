"""Run deterministic mock fixtures or a local, subscription-free source pipeline."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=None)
    parser.add_argument("--mode", choices=["mock", "real"], default="mock")
    parser.add_argument("--stage", choices=["mock", "all"], default="all")
    parser.add_argument("--glass-csv", type=Path, help="User-downloaded WHO GLASS CSV export")
    parser.add_argument(
        "--ncbi-isolates-csv", type=Path, help="User-downloaded NCBI isolate export"
    )
    parser.add_argument(
        "--ncbi-findings-csv", type=Path, help="User-downloaded MicroBIGG-E findings export"
    )
    parser.add_argument(
        "--ncbi-isolates-browser-parquet",
        type=Path,
        help="Optional NCBI Isolates Browser Bronze Parquet export",
    )
    parser.add_argument(
        "--ncbi-browser-source-release",
        help="Exact NCBI Isolates Browser snapshot identifier",
    )
    parser.add_argument(
        "--ncbi-browser-cohort-id",
        default="who-relevant-50k-phase0",
    )
    parser.add_argument(
        "--ncbi-browser-expected-isolates",
        type=int,
        default=50_000,
    )
    parser.add_argument("--source-release", help="Exact source release/export identifier")
    parser.add_argument("--run-id", help="Optional unique output run identifier")
    parser.add_argument(
        "--allow-synthetic",
        action="store_true",
        help="Explicitly permit source CSVs marked as synthetic/mock fixtures",
    )
    args = parser.parse_args()

    for item in (str(ROOT), str(ROOT / "src")):
        if item not in sys.path:
            sys.path.insert(0, item)
    from amr_platform.config import load_config, resolve_data_path
    from amr_platform.contract_validation import validate_all_contract_fixtures
    from scripts.generate_mock_data import CLASSES, COUNTRIES, ORGANISMS, generate

    run_created = False
    try:
        config = load_config(args.config)
        checks = validate_all_contract_fixtures(ROOT)
        if args.mode == "mock":
            output = resolve_data_path(config, "mock_gold_fixture")
            output.parent.mkdir(parents=True, exist_ok=True)
            if output.exists():
                raise FileExistsError(
                    f"Refusing to overwrite synthetic fixture: {output}; move it or choose a new data root."
                )
            row_count = generate(output, seed=42)
            expected = len(COUNTRIES) * len(ORGANISMS) * len(CLASSES) * 9
            if row_count != expected:
                raise ValueError(f"Unexpected synthetic row count {row_count}; expected {expected}")
            print(f"Validated {len(checks)} contract fixture groups.")
            print(f"Generated {row_count} deterministic synthetic rows: {output}")
            print("Synthetic fixtures only; no real surveillance data was processed.")
            return 0

        missing = [
            name
            for name, value in (
                ("--glass-csv", args.glass_csv),
                ("--ncbi-isolates-csv", args.ncbi_isolates_csv),
                ("--ncbi-findings-csv", args.ncbi_findings_csv),
                ("--source-release", args.source_release),
            )
            if value is None
        ]
        if missing:
            parser.error("real mode requires " + ", ".join(missing))
        if args.ncbi_isolates_browser_parquet and not args.ncbi_browser_source_release:
            parser.error("--ncbi-isolates-browser-parquet requires --ncbi-browser-source-release")

        if args.ncbi_browser_expected_isolates < 1:
            parser.error("--ncbi-browser-expected-isolates must be positive")
        from amr_platform.ingestion.glass import normalize_glass_clinical
        from amr_platform.ingestion.ncbi import (
            normalize_ncbi_findings,
            normalize_ncbi_isolates,
        )
        from amr_platform.ingestion.provenance import detect_synthetic_csv_inputs
        from amr_platform.quality.checks import run_quality_checks
        from amr_platform.transforms.bronze import build_bronze
        from amr_platform.transforms.gold import build_gold
        from amr_platform.transforms.silver import build_silver

        source_paths = (args.glass_csv, args.ncbi_isolates_csv, args.ncbi_findings_csv)
        synthetic_sources = detect_synthetic_csv_inputs(source_paths)
        if synthetic_sources and not args.allow_synthetic:
            raise ValueError(
                "Synthetic/mock source markers detected in: "
                + ", ".join(synthetic_sources)
                + ". Re-run only for isolated testing with --allow-synthetic; "
                "never publish this output as real surveillance evidence."
            )
        data_mode = "synthetic" if synthetic_sources else "real"

        run_id = args.run_id or datetime.now(timezone.utc).strftime("run-%Y%m%dT%H%M%SZ")
        if not run_id.replace("-", "").replace("_", "").isalnum():
            raise ValueError("run-id may contain only letters, digits, hyphens and underscores")
        data_root = resolve_data_path(config, "raw").parent
        run_root = data_root / "runs" / run_id
        if run_root.exists():
            raise FileExistsError(f"Run directory already exists; refusing overwrite: {run_root}")
        normalized = run_root / "normalized"
        bronze_dir = run_root / "bronze"
        silver_dir = run_root / "silver"
        gold_dir = run_root / "gold"
        run_root.mkdir(parents=True, exist_ok=False)
        run_created = True
        for directory in (normalized, bronze_dir, silver_dir, gold_dir):
            directory.mkdir(parents=True, exist_ok=False)

        release = args.source_release.strip()
        if not release:
            raise ValueError("source-release must not be empty")
        glass = normalize_glass_clinical(
            args.glass_csv, normalized / "glass_clinical.csv", source_release=release
        )
        isolates = normalize_ncbi_isolates(
            args.ncbi_isolates_csv, normalized / "ncbi_isolates.csv", source_release=release
        )
        findings = normalize_ncbi_findings(
            args.ncbi_findings_csv, normalized / "ncbi_findings.csv", source_release=release
        )
        clinical_bronze = build_bronze(
            normalized / "glass_clinical.csv",
            bronze_dir / "glass_clinical.parquet",
            data_source="WHO_GLASS",
            source_release=release,
        )
        isolate_bronze = build_bronze(
            normalized / "ncbi_isolates.csv",
            bronze_dir / "ncbi_isolates.parquet",
            data_source="NCBI_Pathogen_Detection",
            source_release=release,
        )
        finding_bronze = build_bronze(
            normalized / "ncbi_findings.csv",
            bronze_dir / "ncbi_findings.parquet",
            data_source="NCBI_Pathogen_Detection",
            source_release=release,
        )
        # Silver consumes immutable Bronze isolate/finding files.
        silver_result = build_silver(
            bronze_dir / "ncbi_isolates.parquet",
            bronze_dir / "ncbi_findings.parquet",
            silver_dir,
        )
        # Optional, independent NCBI Isolates Browser Silver branch.
        # Its tables deliberately do not feed the existing Gold mart.
        browser_silver_result = None

        if args.ncbi_isolates_browser_parquet:
            from amr_platform.ingestion.ncbi_isolates_browser import (
                build_ncbi_isolates_browser_silver,
            )

            browser_silver_result = build_ncbi_isolates_browser_silver(
                args.ncbi_isolates_browser_parquet,
                silver_dir / "ncbi_isolates_browser",
                source_release=args.ncbi_browser_source_release,
                cohort_id=args.ncbi_browser_cohort_id,
                expected_isolates=args.ncbi_browser_expected_isolates,
            )
        # Gold consumes canonical clinical CSV and typed Silver genomic tables.
        gold_result = build_gold(
            normalized / "glass_clinical.csv",
            silver_dir / "isolates.parquet",
            silver_dir / "amr_findings.parquet",
            gold_dir,
            data_mode=data_mode,
        )
        scorecard = run_quality_checks(
            silver_dir / "isolates.parquet",
            silver_dir / "amr_findings.parquet",
            gold_dir / "clinical_trend.parquet",
        )
        (run_root / "dq_scorecard.json").write_text(
            json.dumps(scorecard, indent=2) + "\n", encoding="utf-8"
        )
        if not scorecard["passed"]:
            raise ValueError(f"Data-quality gates failed: {scorecard['failed_checks']}")
        artifacts = []
        for path in sorted(run_root.rglob("*")):
            if path.is_file() and path.name != "release_metadata.json":
                artifacts.append(
                    {
                        "path": path.relative_to(run_root).as_posix(),
                        "size_bytes": path.stat().st_size,
                    }
                )
        metadata = {
            "release_id": run_id,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "data_mode": data_mode,
            "synthetic_data_warning": (
                "Synthetic/mock fixtures only; not real surveillance evidence."
                if data_mode == "synthetic"
                else None
            ),
            "source_release": release,
            "sources": {
                "who_glass": glass,
                "ncbi_isolates": isolates,
                "ncbi_findings": findings,
            },
            "bronze": [clinical_bronze, isolate_bronze, finding_bronze],
            "silver": silver_result,
            "ncbi_isolates_browser": browser_silver_result,
            "gold": gold_result,
            "quality": {
                "passed": scorecard["passed"],
                "checks_passed": scorecard["checks_passed"],
                "checks_total": scorecard["checks_total"],
            },
            "artifacts": artifacts,
            "storage": "local Parquet; no cloud account required",
        }
        (run_root / "release_metadata.json").write_text(
            json.dumps(metadata, indent=2, default=str) + "\n", encoding="utf-8"
        )
        print(f"{data_mode.upper()} DATA PIPELINE PASSED: {run_root}")
        print(f"Gold tables: {gold_dir}")
        print(f"DQ: {scorecard['checks_passed']}/{scorecard['checks_total']} checks passed")
        return 0
    except Exception as exc:
        failed_root = locals().get("run_root")

        if run_created and isinstance(failed_root, Path) and failed_root.is_dir():
            failure_record = {
                "status": "failed",
                "failed_at_utc": datetime.now(timezone.utc).isoformat(),
                "error_type": type(exc).__name__,
                "error": str(exc),
            }

            try:
                (failed_root / "failure.json").write_text(
                    json.dumps(failure_record, indent=2) + "\n",
                    encoding="utf-8",
                )
                print(
                    f"Failure evidence preserved: {failed_root / 'failure.json'}",
                    file=sys.stderr,
                )
            except OSError as write_error:
                print(
                    f"Could not write failure record: {write_error}",
                    file=sys.stderr,
                )

        print(f"PIPELINE FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
