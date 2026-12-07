#!/usr/bin/env python3
"""Unit tests for the Bolivian/LATAM synthetic SMS generator (HU-14)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ml.scripts.data_schema import COLUMNS, LABELS, ORIGINS, SPLITS
from ml.scripts.download_sources import compute_sha256
from ml.scripts.generate_synthetic import (
    DEFAULT_RANDOM_STATE,
    generate_synthetic_dataset,
    write_synthetic_dataset,
)


def test_synthetic_generator_is_deterministic_with_seed_42(tmp_path: Path):
    df1 = generate_synthetic_dataset(per_class=60, random_state=DEFAULT_RANDOM_STATE)
    df2 = generate_synthetic_dataset(per_class=60, random_state=DEFAULT_RANDOM_STATE)
    pd.testing.assert_frame_equal(df1, df2)

    out1 = tmp_path / "run1.csv"
    out2 = tmp_path / "run2.csv"
    write_synthetic_dataset(
        output_path=out1, per_class=60, random_state=DEFAULT_RANDOM_STATE
    )
    write_synthetic_dataset(
        output_path=out2, per_class=60, random_state=DEFAULT_RANDOM_STATE
    )
    assert compute_sha256(out1) == compute_sha256(out2)


def test_synthetic_generator_produces_both_classes_without_duplicates():
    df = generate_synthetic_dataset(per_class=80, random_state=42)

    assert len(df) == 160
    assert set(df["label"]) == {"ham", "spam"}
    assert (df["label"] == "ham").sum() == 80
    assert (df["label"] == "spam").sum() == 80

    normalized_texts = df["text"].astype(str).str.strip().str.lower()
    assert normalized_texts.is_unique, "Duplicate synthetic texts detected"


def test_synthetic_generator_conforms_to_data_schema():
    df = generate_synthetic_dataset(per_class=50, random_state=42)

    assert list(df.columns) == COLUMNS
    assert df.isnull().sum().sum() == 0
    assert (df["text"].astype(str).str.strip() == "").sum() == 0
    assert set(df["label"]).issubset(set(LABELS))
    assert set(df["origin"]).issubset(set(ORIGINS))
    assert set(df["split"]).issubset(set(SPLITS))
    assert set(df["source"]) == {"synthetic_bo"}
    assert set(df["origin"]) == {"synthetic"}
