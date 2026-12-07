"""Exact and quasi-duplicate removal plus deterministic group_key assignment."""

from __future__ import annotations

import hashlib
import html
import re
import unicodedata

import pandas as pd

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_WHITESPACE_RE = re.compile(r"\s+")


def normalize_for_dedup(text: str) -> str:
    """Produce a canonical ASCII-folded lowercase alphanumeric key for quasi-duplicate detection."""
    unescaped = html.unescape(str(text)).lower()
    decomposed = unicodedata.normalize("NFKD", unescaped)
    ascii_folded = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    alnum = _NON_ALNUM_RE.sub(" ", ascii_folded)
    return _WHITESPACE_RE.sub(" ", alnum).strip()


def compute_group_key(text: str) -> str:
    """Compute a deterministic group identifier from the normalized text."""
    norm = normalize_for_dedup(text)
    digest = hashlib.sha1(norm.encode("utf-8")).hexdigest()[:12]
    return f"grp_{digest}"


def deduplicate_exact(df: pd.DataFrame) -> pd.DataFrame:
    """Remove exact duplicate texts, keeping the first occurrence."""
    return df.drop_duplicates(subset=["text"], keep="first").reset_index(drop=True)


def deduplicate_quasi(df: pd.DataFrame) -> pd.DataFrame:
    """Remove quasi-duplicate texts sharing the same normalized key."""
    if df.empty:
        return df.copy()
    norm_keys = df["text"].map(normalize_for_dedup)
    mask = ~norm_keys.duplicated(keep="first")
    return df.loc[mask].reset_index(drop=True)


def assign_group_keys(df: pd.DataFrame) -> pd.DataFrame:
    """Populate missing or empty group_key values deterministically from normalized text."""
    result = df.copy()
    if "group_key" not in result.columns:
        result["group_key"] = ""

    missing_mask = result["group_key"].isna() | (
        result["group_key"].astype(str).str.strip() == ""
    )
    if missing_mask.any():
        result.loc[missing_mask, "group_key"] = result.loc[missing_mask, "text"].map(
            compute_group_key
        )
    result["group_key"] = result["group_key"].astype(str).str.strip()
    return result


def deduplicate_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Run exact deduplication, quasi-deduplication, and group_key assignment."""
    deduped = deduplicate_exact(df)
    deduped = deduplicate_quasi(deduped)
    deduped = assign_group_keys(deduped)
    return deduped
