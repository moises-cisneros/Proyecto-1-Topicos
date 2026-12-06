"""Text cleaning and IMC25 marker normalization for SMS Sentinel datasets."""

from __future__ import annotations

import html
import re

import pandas as pd

TOKEN_URL = "TOKEN_URL"
TOKEN_TEL = "TOKEN_TEL"
TOKEN_NUM = "TOKEN_NUM"

_URL_MARKERS = re.compile(r"<URL>", re.IGNORECASE)
_PHONE_MARKERS = re.compile(r"<PHONE_NUMBER>", re.IGNORECASE)
_NUMERIC_MARKERS = re.compile(
    r"<(?:DATE_TIME|NUMBER|DECIMAL|CREDIT_CARD|IBAN_CODE|IP_ADDRESS|US_SSN|CRYPTO)>",
    re.IGNORECASE,
)
_DISCARD_MARKERS = re.compile(r"<(?:NAMED_ENTITY|LOCATION|NRP)>", re.IGNORECASE)
_WHITESPACE_RE = re.compile(r"\s+")


def clean_text(text: str) -> str:
    """Decode HTML entities, map IMC25 placeholders to canonical tokens, and normalize whitespace."""
    if text is None or (isinstance(text, float) and pd.isna(text)):
        return ""

    value = html.unescape(str(text))
    value = _URL_MARKERS.sub(f" {TOKEN_URL} ", value)
    value = _PHONE_MARKERS.sub(f" {TOKEN_TEL} ", value)
    value = _NUMERIC_MARKERS.sub(f" {TOKEN_NUM} ", value)
    value = _DISCARD_MARKERS.sub(" ", value)
    value = _WHITESPACE_RE.sub(" ", value).strip()
    return value


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Apply text cleaning and label normalization, dropping rows that become empty."""
    cleaned = df.copy()
    cleaned["text"] = cleaned["text"].map(clean_text)
    if "label" in cleaned.columns:
        cleaned["label"] = cleaned["label"].astype(str).str.strip().str.lower()
    cleaned = cleaned[cleaned["text"] != ""].reset_index(drop=True)
    return cleaned
