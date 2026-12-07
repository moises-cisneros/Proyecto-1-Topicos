"""Data contract of the training corpus. Every source adapter must return these columns."""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd

COLUMNS = [
    "id",
    "text",
    "label",
    "category",
    "source",
    "origin",
    "country",
    "group_key",
    "split",
]

LABELS = ["ham", "spam"]
ORIGINS = ["real", "synthetic"]
SPLITS = ["train", "test", "challenge_dev", "challenge_final"]

REQUIRED_NON_EMPTY = ("id", "text", "label", "source", "origin", "group_key", "split")


def validate_schema(
    df: pd.DataFrame,
    *,
    allowed_splits: Iterable[str] | None = None,
    require_exact_columns: bool = True,
) -> None:
    """Validate that a DataFrame conforms to the standard SMS Sentinel data contract.

    Raises:
        ValueError: If columns are missing/unexpected, required values are null/empty,
            or categorical fields contain values outside the allowed domains.
    """
    if not isinstance(df, pd.DataFrame):
        raise ValueError("Input must be a pandas DataFrame.")

    missing = [col for col in COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required schema columns: {missing}")

    if require_exact_columns and list(df.columns) != COLUMNS:
        extra = [col for col in df.columns if col not in COLUMNS]
        if extra:
            raise ValueError(f"Unexpected columns not in schema: {extra}")
        raise ValueError(
            f"Columns must match exact order {COLUMNS}, got {list(df.columns)}"
        )

    if df.empty:
        raise ValueError("DataFrame cannot be empty.")

    for col in COLUMNS:
        if df[col].isnull().any():
            raise ValueError(f"Null values found in column '{col}'.")

    for col in REQUIRED_NON_EMPTY:
        non_string = ~df[col].map(lambda v: isinstance(v, str))
        if non_string.any():
            raise ValueError(f"Column '{col}' must contain string values.")
        empty_mask = df[col].str.strip() == ""
        if empty_mask.any():
            raise ValueError(
                f"Empty or whitespace-only values found in column '{col}'."
            )

    invalid_labels = set(df["label"].unique()) - set(LABELS)
    if invalid_labels:
        raise ValueError(
            f"Invalid label values {sorted(invalid_labels)}; expected subset of {LABELS}."
        )

    invalid_origins = set(df["origin"].unique()) - set(ORIGINS)
    if invalid_origins:
        raise ValueError(
            f"Invalid origin values {sorted(invalid_origins)}; expected subset of {ORIGINS}."
        )

    valid_splits = set(allowed_splits) if allowed_splits is not None else set(SPLITS)
    invalid_splits = set(df["split"].unique()) - valid_splits
    if invalid_splits:
        raise ValueError(
            f"Invalid split values {sorted(invalid_splits)}; expected subset of {sorted(valid_splits)}."
        )
