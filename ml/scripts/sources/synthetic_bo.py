"""Source adapter for the Bolivian/LATAM synthetic SMS generator (MIT)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ml.scripts.generate_synthetic import (
    DEFAULT_RANDOM_STATE,
    generate_synthetic_dataset,
)
from ml.scripts.sources._common import normalize_source_dataframe

NAME = "synthetic_bo"
ORIGIN = "synthetic"
LICENSE = "MIT"
DEFAULT_RAW_PATH = Path("ml/data/raw/synthetic_bo/synthetic_bo.csv")


def load(
    raw_path: Path = DEFAULT_RAW_PATH,
    random_state: int = DEFAULT_RANDOM_STATE,
) -> pd.DataFrame:
    """Load synthetic Bolivian SMS dataset from CSV or generate deterministically."""
    path = Path(raw_path)
    if path.is_file():
        df = pd.read_csv(path)
    else:
        df = generate_synthetic_dataset(random_state=random_state)
    return normalize_source_dataframe(
        df, source_name=NAME, origin=ORIGIN, default_country="BO"
    )
