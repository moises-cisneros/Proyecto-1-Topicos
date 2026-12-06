"""Source adapter for the baseline Spanish SMS dataset (ml/data/raw/sms_spanish.csv)."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import pandas as pd

from ml.scripts.data_schema import COLUMNS

NAME = "sms_spanish"
DEFAULT_RAW_PATH = Path(__file__).resolve().parents[2] / "data" / "raw" / "sms_spanish.csv"


def load(raw_path: Optional[Path | str] = None) -> pd.DataFrame:
    """Load the raw Spanish SMS corpus and map it to the standard data schema."""
    path = Path(raw_path) if raw_path is not None else DEFAULT_RAW_PATH
    if not path.exists():
        raise FileNotFoundError(f"No se encontró el archivo crudo en: {path}")

    df = pd.read_csv(path)
    if "label" not in df.columns or "text" not in df.columns:
        raise ValueError("El dataset debe contener las columnas 'label' y 'text'.")

    mapped = pd.DataFrame(
        {
            "id": [f"{NAME}_{idx:05d}" for idx in range(len(df))],
            "text": df["text"].astype(str),
            "label": df["label"].astype(str).str.strip().str.lower(),
            "category": "general",
            "source": NAME,
            "origin": "real",
            "country": "ES",
            "group_key": "",
            "split": "train",
        }
    )
    return mapped[COLUMNS]
