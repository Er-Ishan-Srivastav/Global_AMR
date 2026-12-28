
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

FILE = Path("data/raw/ncbi/ncbi_isolates_phase0_50k.parquet")
OUTPUT = Path("data/integration-audit/ncbi-phase0-audit")


def count_genotypes(value):
    if value is None:
        return 0
    if isinstance(value, (list, tuple, np.ndarray)):
        return len(value)
    return 0


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)

    print("Reading NCBI Parquet...")
    table = pq.read_table(FILE)
    df = table.to_pandas()

    df["genotype_record_count"] = (
        df["AMR_genotypes"].apply(count_genotypes)
    )

    print("\n=== DATASET ===")
    print("Rows:", len(df))
    print("Columns:", len(df.columns))

    print("\n=== TAXONOMIC SUMMARY ===")

    summary = (
        df.groupby("taxgroup_name")
        .agg(
            isolates=("asm_acc", "size"),
            unique_assemblies=("asm_acc", "nunique"),
            zero_hit=("number_amr_genes", lambda x: (x == 0).sum()),
            genotype_records=("genotype_record_count", "sum"),
            isolates_with_findings=(
                "genotype_record_count",
                lambda x: (x > 0).sum(),
            ),
        )
        .reset_index()
    )

    print(summary.to_string(index=False))
    summary.to_csv(OUTPUT / "taxonomic_summary.csv", index=False)

    print("\n=== GENOTYPE CONSISTENCY ===")

    df["count_matches"] = (
        df["number_amr_genes"] == df["genotype_record_count"]
    )

    mismatches = df.loc[
        ~df["count_matches"],
        [
            "taxgroup_name",
            "asm_acc",
            "number_amr_genes",
            "genotype_record_count",
        ],
    ]

    print("Total nested genotype records:",
          int(df["genotype_record_count"].sum()))
    print("Records with findings:",
          int((df["genotype_record_count"] > 0).sum()))
    print("Zero-hit isolates:",
          int((df["number_amr_genes"] == 0).sum()))
    print("Count mismatches:", len(mismatches))

    mismatches.to_csv(
        OUTPUT / "genotype_count_mismatches.csv",
        index=False,
    )

    print("\n=== ACCEPTANCE CHECKS ===")

    checks = {
        "50k_records": len(df) == 50000,
        "10_taxonomic_groups": df["taxgroup_name"].nunique() == 10,
        "5000_per_group": bool((summary["isolates"] == 5000).all()),
        "unique_assembly_accessions": (
            df["asm_acc"].nunique() == len(df)
        ),
        "genotype_count_consistency": len(mismatches) == 0,
    }

    for name, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'}: {name}")

    report = {
        "rows": len(df),
        "columns": len(table.column_names),
        "total_genotype_records": int(
            df["genotype_record_count"].sum()
        ),
        "isolates_with_findings": int(
            (df["genotype_record_count"] > 0).sum()
        ),
        "zero_hit_isolates": int(
            (df["number_amr_genes"] == 0).sum()
        ),
        "genotype_count_mismatches": len(mismatches),
        "checks": checks,
    }

    (OUTPUT / "audit_report.json").write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\nAudit completed.")


if __name__ == "__main__":
    main()
