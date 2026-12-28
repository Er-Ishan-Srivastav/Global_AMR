"""Source-file provenance checks used before local ingestion."""
from __future__ import annotations

import csv
from collections.abc import Iterable
from pathlib import Path


def detect_synthetic_csv_inputs(paths: Iterable[str | Path]) -> list[str]:
    """Return paths whose provenance columns explicitly mark them synthetic.

    Only known provenance columns are inspected; arbitrary scientific values are not
    interpreted as provenance. Empty/missing files are left for their adapters to reject.
    """
    marked: list[str] = []
    marker_columns = {"data_source", "source_release", "reporting_status"}
    markers = {"synthetic", "synthetic_fixture", "mock", "mock_fixture", "test_fixture"}
    for item in paths:
        path = Path(item)
        if not path.is_file():
            continue
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                continue
            columns = {name.strip().casefold() for name in reader.fieldnames if name}
            selected = marker_columns & columns
            for row in reader:
                for column in selected:
                    value = next(
                        (value for key, value in row.items()
                         if key and key.strip().casefold() == column),
                        None,
                    )
                    normalized = (value or "").strip().casefold().replace("-", "_").replace(" ", "_")
                    if normalized in markers or "synthetic" in normalized or normalized.startswith("mock_"):
                        marked.append(str(path))
                        break
                if str(path) in marked:
                    break
    return marked
