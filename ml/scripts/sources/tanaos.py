"""Source adapter for the Tanaos synthetic Spanish SMS dataset (MIT)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ml.scripts.sources._common import normalize_source_dataframe

NAME = "tanaos"
ORIGIN = "synthetic"
LICENSE = "MIT"
DEFAULT_RAW_PATH = Path("ml/data/raw/tanaos/tanaos_es.csv")


def load(raw_path: Path = DEFAULT_RAW_PATH) -> pd.DataFrame:
    """Load Tanaos synthetic Spanish SMS dataset conforming to data_schema.py."""
    path = Path(raw_path)
    if not path.is_file():
        raise FileNotFoundError(
            f"Tanaos raw file not found at {path}. Run: python -m ml.scripts.download_sources --source tanaos"
        )
    df = pd.read_csv(path)
    return normalize_source_dataframe(
        df, source_name=NAME, origin=ORIGIN, default_country="LATAM"
    )
