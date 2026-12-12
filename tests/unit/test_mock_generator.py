import csv
from pathlib import Path

from scripts.generate_mock_data import CLASSES, COUNTRIES, ORGANISMS, generate


def test_mock_generator_is_deterministic_and_explicitly_synthetic(tmp_path: Path):
    first, second = tmp_path / "first.csv", tmp_path / "second.csv"
    expected = len(COUNTRIES) * len(ORGANISMS) * len(CLASSES) * 9
    assert generate(first, seed=42) == expected
    assert generate(second, seed=42) == expected
    assert first.read_bytes() == second.read_bytes()
    with first.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows
    assert {row["data_source"] for row in rows} == {
        "SYNTHETIC_FIXTURE_NOT_REAL_SURVEILLANCE"
    }
    assert {row["data_confidence"] for row in rows}.issubset({"low", "medium", "high"})
