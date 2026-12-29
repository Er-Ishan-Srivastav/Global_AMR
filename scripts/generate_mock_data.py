#!/usr/bin/env python3
"""Generate deterministic synthetic Gold fixtures; never represent them as surveillance data."""

from __future__ import annotations

import argparse
import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COUNTRIES = [
    ("ARG", "Argentina"),
    ("AUS", "Australia"),
    ("AUT", "Austria"),
    ("BGD", "Bangladesh"),
    ("BEL", "Belgium"),
    ("BRA", "Brazil"),
    ("CAN", "Canada"),
    ("CHL", "Chile"),
    ("CHN", "China"),
    ("COL", "Colombia"),
    ("DNK", "Denmark"),
    ("EGY", "Egypt"),
    ("FIN", "Finland"),
    ("FRA", "France"),
    ("DEU", "Germany"),
    ("GHA", "Ghana"),
    ("GRC", "Greece"),
    ("IND", "India"),
    ("IDN", "Indonesia"),
    ("IRL", "Ireland"),
    ("ISL", "Iceland"),
    ("ITA", "Italy"),
    ("JPN", "Japan"),
    ("KEN", "Kenya"),
    ("LUX", "Luxembourg"),
    ("MYS", "Malaysia"),
    ("MEX", "Mexico"),
    ("NPL", "Nepal"),
    ("NLD", "Netherlands"),
    ("NZL", "New Zealand"),
    ("NGA", "Nigeria"),
    ("NOR", "Norway"),
    ("PAK", "Pakistan"),
    ("PER", "Peru"),
    ("PHL", "Philippines"),
    ("POL", "Poland"),
    ("PRT", "Portugal"),
    ("ZAF", "South Africa"),
    ("KOR", "South Korea"),
    ("ESP", "Spain"),
    ("SWE", "Sweden"),
    ("THA", "Thailand"),
    ("GBR", "United Kingdom"),
    ("USA", "United States"),
    ("VNM", "Vietnam"),
]
ORGANISMS = [("ECOLI", "Escherichia coli"), ("KPN", "Klebsiella pneumoniae")]
CLASSES = [
    ("CARBAPENEM", "Carbapenems"),
    ("THIRD_GEN_CEPHALOSPORIN", "3rd-gen Cephalosporins"),
]
FIELDNAMES = [
    "country_iso3",
    "country_name",
    "year",
    "organism_id",
    "organism_name",
    "antibiotic_class",
    "antibiotic_class_name",
    "resistance_prevalence",
    "prev_ci_low",
    "prev_ci_high",
    "yoy_change",
    "slope_3y",
    "tested_n",
    "n_isolates",
    "gene_detect_freq",
    "resistance_diversity",
    "coverage_score",
    "data_confidence",
    "data_source",
]


def generate(output: Path, seed: int = 42) -> int:
    rng = random.Random(seed)
    output.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for iso3, country in COUNTRIES:
        for organism_id, organism_name in ORGANISMS:
            for antibiotic_class_id, antibiotic_class_name in CLASSES:
                base = rng.uniform(0.12, 0.38)
                slope = rng.uniform(-0.006, 0.014)
                history: list[float] = []
                prior = None
                for year in range(2016, 2025):
                    tested_n = (
                        rng.randint(7, 24) if iso3 in {"ISL", "LUX"} else rng.randint(45, 420)
                    )
                    value = base + slope * (year - 2016) + rng.uniform(-0.025, 0.025)
                    # Deliberate shifts exist only to exercise synthetic alert test cases.
                    if iso3 in {"IND", "BRA", "ZAF"} and year >= 2021 and organism_id == "ECOLI":
                        value += 0.22
                    prevalence = max(0.02, min(0.94, value))
                    half_width = min(
                        0.18,
                        1.96 * ((prevalence * (1 - prevalence) / max(tested_n, 1)) ** 0.5),
                    )
                    ci_low = max(0.0, prevalence - half_width)
                    ci_high = min(1.0, prevalence + half_width)
                    yoy = None if prior is None else round(prevalence - prior, 5)
                    history = (history + [prevalence])[-3:]
                    slope_3y = (
                        round((history[-1] - history[0]) / max(len(history) - 1, 1), 5)
                        if len(history) >= 2
                        else None
                    )
                    rows.append(
                        {
                            "country_iso3": iso3,
                            "country_name": country,
                            "year": year,
                            "organism_id": organism_id,
                            "organism_name": organism_name,
                            "antibiotic_class": antibiotic_class_id,
                            "antibiotic_class_name": antibiotic_class_name,
                            "resistance_prevalence": round(prevalence, 5),
                            "prev_ci_low": round(ci_low, 5),
                            "prev_ci_high": round(ci_high, 5),
                            "yoy_change": yoy,
                            "slope_3y": slope_3y,
                            "tested_n": tested_n,
                            "n_isolates": rng.randint(20, 500),
                            "gene_detect_freq": round(
                                max(0.0, min(1.0, prevalence * rng.uniform(0.55, 0.95))), 5
                            ),
                            "resistance_diversity": round(rng.uniform(0.2, 1.5), 5),
                            "coverage_score": round(min(1.0, tested_n / 100.0), 4),
                            "data_confidence": (
                                "low" if tested_n < 30 else "medium" if tested_n < 100 else "high"
                            ),
                            "data_source": "SYNTHETIC_FIXTURE_NOT_REAL_SURVEILLANCE",
                        }
                    )
                    prior = prevalence
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=None)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    src = ROOT / "src"
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))
    from amr_platform.config import load_config, resolve_data_path

    config = load_config(args.config)
    output = args.output or resolve_data_path(config, "mock_gold_fixture")
    count = generate(output, args.seed)
    print(f"Generated {count} SYNTHETIC rows: {output}")
    print("Not real surveillance data. Do not use for epidemiological conclusions.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
