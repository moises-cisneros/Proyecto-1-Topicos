"""Source adapter for the IMC25 Spanish real SMS smishing corpus (CC BY 4.0)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ml.scripts.sources._common import normalize_source_dataframe

NAME = "imc25"
ORIGIN = "real"
LICENSE = "CC BY 4.0"
DEFAULT_RAW_PATH = Path("ml/data/raw/imc25/imc25_es.csv")


def load(raw_path: Path = DEFAULT_RAW_PATH) -> pd.DataFrame:
    """Load IMC25 Spanish SMS dataset conforming to data_schema.py."""
    path = Path(raw_path)
    if not path.is_file():
        raise FileNotFoundError(
            f"IMC25 raw file not found at {path}. Run: python -m ml.scripts.download_sources --source imc25"
        )
    df = pd.read_csv(path)
    return normalize_source_dataframe(
        df, source_name=NAME, origin=ORIGIN, default_country="ES"
    )
