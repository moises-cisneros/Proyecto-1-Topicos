"""Unit tests for ml/scripts/data_schema.py."""

import pandas as pd
import pytest

from ml.scripts.data_schema import COLUMNS, LABELS, ORIGINS, SPLITS, validate_schema


def _make_valid_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "id": "sms_001",
                "text": "Hola, confirmamos tu cita para mañana.",
                "label": "ham",
                "category": "general",
                "source": "sms_spanish",
                "origin": "real",
                "country": "ES",
                "group_key": "grp_001",
                "split": "train",
            },
            {
                "id": "sms_002",
                "text": "Gana un premio urgente en TOKEN_URL",
                "label": "spam",
                "category": "phishing",
                "source": "sms_spanish",
                "origin": "real",
                "country": "ES",
                "group_key": "grp_002",
                "split": "test",
            },
        ]
    )


def test_schema_constants():
    assert COLUMNS == [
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
    assert LABELS == ["ham", "spam"]
    assert ORIGINS == ["real", "synthetic"]
    assert SPLITS == ["train", "test", "challenge_dev", "challenge_final"]


def test_validate_schema_accepts_valid_dataframe():
    df = _make_valid_df()
    validate_schema(df)


def test_validate_schema_fails_on_missing_column():
    df = _make_valid_df().drop(columns=["group_key"])
    with pytest.raises(ValueError, match="Missing required schema columns"):
        validate_schema(df)


def test_validate_schema_fails_on_extra_column():
    df = _make_valid_df()
    df["extra"] = "x"
    with pytest.raises(ValueError, match="Unexpected columns"):
        validate_schema(df)


def test_validate_schema_fails_on_invalid_label():
    df = _make_valid_df()
    df.loc[0, "label"] = "phishing"
    with pytest.raises(ValueError, match="Invalid label values"):
        validate_schema(df)


def test_validate_schema_fails_on_invalid_origin():
    df = _make_valid_df()
    df.loc[0, "origin"] = "generated"
    with pytest.raises(ValueError, match="Invalid origin values"):
        validate_schema(df)


def test_validate_schema_fails_on_invalid_split():
    df = _make_valid_df()
    df.loc[0, "split"] = "validation"
    with pytest.raises(ValueError, match="Invalid split values"):
        validate_schema(df)


def test_validate_schema_fails_on_empty_text_or_non_string():
    df = _make_valid_df()
    df.loc[0, "text"] = "   "
    with pytest.raises(ValueError, match="Empty or whitespace-only"):
        validate_schema(df)

    df_num = _make_valid_df()
    df_num["text"] = [123, "ok"]
    with pytest.raises(ValueError, match="must contain string values"):
        validate_schema(df_num)


def test_validate_schema_fails_on_nulls():
    df = _make_valid_df()
    df.loc[1, "source"] = None
    with pytest.raises(ValueError, match="Null values found"):
        validate_schema(df)
