"""Member 2: NCBI adapter. Map source-specific headers to contracts/ncbi_*.schema.json."""
from pathlib import Path


def normalize_ncbi_isolates(input_path: Path, output_path: Path) -> None:
    """TODO: normalize one row per isolate; preserve source/version metadata."""
    raise NotImplementedError


def normalize_ncbi_findings(input_path: Path, output_path: Path) -> None:
    """TODO: emit one row per genomic / phenotype finding; do not conflate types."""
    raise NotImplementedError
