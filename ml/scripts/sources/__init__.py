"""Source adapters package for SMS Sentinel (ml/scripts/sources/).

Each adapter module exposes:
- NAME: canonical source identifier matching ml/data/sources.json
- ORIGIN: 'real' or 'synthetic'
- load(...): returns a DataFrame conforming to ml/scripts/data_schema.py
"""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from typing import Any

import pandas as pd

from ml.scripts.data_schema import COLUMNS, LABELS, ORIGINS, SPLITS

DEFAULT_SOURCES_CONFIG = Path("ml/data/sources.json")


def normalize_source_dataframe(
    df: pd.DataFrame,
    source_name: str,
    origin: str,
    default_country: str = "LATAM",
    default_split: str = "train",
) -> pd.DataFrame:
    """Normalize a raw source DataFrame to the standard data_schema.py contract."""
    if origin not in ORIGINS:
        raise ValueError(f"Invalid origin '{origin}'; expected one of {ORIGINS}")
    if default_split not in SPLITS:
        raise ValueError(f"Invalid split '{default_split}'; expected one of {SPLITS}")

    if "text" not in df.columns or "label" not in df.columns:
        raise ValueError(f"Source '{source_name}' must contain 'text' and 'label' columns")

    out = pd.DataFrame()
    out["text"] = df["text"].astype(str).str.strip()
    out["label"] = df["label"].astype(str).str.strip().str.lower()

    if "id" in df.columns:
        out["id"] = df["id"].astype(str).str.strip()
    else:
        out["id"] = [f"{source_name}_{i + 1:05d}" for i in range(len(df))]

    out["category"] = (
        df["category"].astype(str).str.strip()
        if "category" in df.columns
        else "general"
    )
    out["source"] = source_name
    out["origin"] = origin
    out["country"] = (
        df["country"].astype(str).str.strip()
        if "country" in df.columns
        else default_country
    )
    out["group_key"] = (
        df["group_key"].astype(str).str.strip()
        if "group_key" in df.columns
        else out["id"]
    )
    out["split"] = (
        df["split"].astype(str).str.strip()
        if "split" in df.columns
        else default_split
    )

    out = out[out["text"] != ""].copy()
    invalid_labels = set(out["label"]) - set(LABELS)
    if invalid_labels:
        raise ValueError(f"Source '{source_name}' has invalid labels: {invalid_labels}")

    return out[COLUMNS].reset_index(drop=True)


def apply_source_cap(
    df: pd.DataFrame,
    max_rows: int | None,
    random_state: int = 42,
) -> pd.DataFrame:
    """Deterministically cap a source DataFrame to at most max_rows rows."""
    if max_rows is None or max_rows <= 0 or len(df) <= max_rows:
        return df.reset_index(drop=True)

    # Stratified sample when both classes exist to preserve class balance
    if df["label"].nunique() > 1 and max_rows >= df["label"].nunique():
        sampled_parts = []
        total = len(df)
        for _, group in df.groupby("label", sort=True):
            n_take = max(1, round(max_rows * len(group) / total))
            n_take = min(n_take, len(group))
            sampled_parts.append(group.sample(n=n_take, random_state=random_state))
        capped = pd.concat(sampled_parts, ignore_index=True)
        if len(capped) > max_rows:
            capped = capped.sample(n=max_rows, random_state=random_state)
        return capped.sort_values("id", kind="mergesort").reset_index(drop=True)

    return (
        df.sample(n=max_rows, random_state=random_state)
        .sort_values("id", kind="mergesort")
        .reset_index(drop=True)
    )


def load_configured_sources(
    config_path: Path = DEFAULT_SOURCES_CONFIG,
    random_state: int | None = None,
) -> pd.DataFrame:
    """Discover adapters from sources.json, load each, and enforce per-source caps."""
    with config_path.open("r", encoding="utf-8") as fh:
        config: dict[str, Any] = json.load(fh)

    seed = int(random_state if random_state is not None else config.get("random_state", 42))
    frames: list[pd.DataFrame] = []

    for entry in config["sources"]:
        module = importlib.import_module(entry["adapter"])
        raw_path = Path(entry["raw_path"]) if entry.get("raw_path") else None
        df = module.load(raw_path=raw_path) if raw_path is not None else module.load()
        capped = apply_source_cap(df, max_rows=entry.get("max_rows"), random_state=seed)
        frames.append(capped)

    if not frames:
        return pd.DataFrame(columns=COLUMNS)
    return pd.concat(frames, ignore_index=True)[COLUMNS]
