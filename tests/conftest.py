import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for item in (str(ROOT), str(ROOT / "src")):
    if item not in sys.path:
        sys.path.insert(0, item)


@pytest.fixture
def sample_dir() -> Path:
    return ROOT / "data" / "sample"
