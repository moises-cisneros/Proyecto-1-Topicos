#!/usr/bin/env python3
"""Integration tests for multi-source discovery, per-source caps, and prepare_data (HU-14)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from ml.scripts import prepare_data
from ml.scripts.data_schema import COLUMNS, LABELS, ORIGINS, SPLITS
from ml.scripts.download_sources import compute_sha256
from ml.scripts.sources import discover_sources, imc25, synthetic_bo, tanaos
from ml.scripts.sources._common import apply_source_cap

ROOT = Path(__file__).resolve().parent.parent
CHALLENGE_DEV_PATH = ROOT / "ml/data/challenge/challenge_dev.csv"
CHALLENGE_FINAL_PATH = ROOT / "ml/data/challenge/challenge_final.csv"

HU14_SOURCES = {"imc25": imc25, "tanaos": tanaos, "synthetic_bo": synthetic_bo}


def load_capped_sources(
    caps: dict[str, int] | None = None, random_state: int = 42
) -> pd.DataFrame:
    """Load the HU-14 adapters through discovery, applying per-source caps."""
    discovered = {m.NAME: m for m in discover_sources() if m.NAME in HU14_SOURCES}
    assert set(discovered) == set(HU14_SOURCES), (
        "discover_sources() must find the HU-14 adapters"
    )
    config = json.loads((ROOT / "ml/data/sources.json").read_text(encoding="utf-8"))[
        "sources"
    ]
    frames = []
    for name, module in discovered.items():
        cap = (caps or {}).get(name, config[name]["max_rows"])
        frames.append(
            apply_source_cap(module.load(), max_rows=cap, random_state=random_state)
        )
    return pd.concat(frames, ignore_index=True)[COLUMNS]


def test_all_source_adapters_conform_to_schema_and_preserve_provenance():
    expected = [
        (imc25, "imc25", "real"),
        (tanaos, "tanaos", "synthetic"),
        (synthetic_bo, "synthetic_bo", "synthetic"),
    ]
    for module, expected_name, expected_origin in expected:
        assert expected_name == module.NAME
        df = module.load()
        assert len(df) > 0
        assert list(df.columns) == COLUMNS
        assert df.isnull().sum().sum() == 0
        assert set(df["label"]).issubset(set(LABELS))
        assert set(df["origin"]).issubset(set(ORIGINS))
        assert set(df["split"]).issubset(set(SPLITS))
        assert set(df["source"]) == {expected_name}
        assert set(df["origin"]) == {expected_origin}


def test_sources_have_no_overlap_with_challenge_sets():
    combined = load_capped_sources()
    source_texts = {str(t).strip().lower() for t in combined["text"]}

    for challenge_path in (CHALLENGE_DEV_PATH, CHALLENGE_FINAL_PATH):
        challenge_df = pd.read_csv(challenge_path)
        challenge_texts = {str(t).strip().lower() for t in challenge_df["text"]}
        assert source_texts.isdisjoint(challenge_texts), (
            f"Leakage detected between configured sources and {challenge_path.name}"
        )


def test_per_source_caps_enforced_and_reproducible():
    caps = {"imc25": 6, "tanaos": 8, "synthetic_bo": 20}
    df1 = load_capped_sources(caps=caps, random_state=42)
    df2 = load_capped_sources(caps=caps, random_state=42)

    pd.testing.assert_frame_equal(df1, df2)
    for source_name, cap in caps.items():
        count = (df1["source"] == source_name).sum()
        assert 0 < count <= cap, (
            f"Source '{source_name}' exceeded cap {cap}: got {count}"
        )


def test_prepare_splits_reproducible_with_multisource_mix(tmp_path: Path):
    config_path = ROOT / "ml/data/sources.json"
    results = []
    for run in ("a", "b"):
        out_dir = tmp_path / f"processed_{run}"
        train, test = prepare_data.prepare_splits(
            processed_dir=out_dir,
            sources_config_path=config_path,
            manifest_path=tmp_path / f"MANIFEST_{run}.md",
            challenge_dir=None,
            sources=[m for m in discover_sources() if m.NAME in HU14_SOURCES],
            random_state=42,
        )
        results.append((train, test, out_dir))

    (train_1, test_1, dir_1), (train_2, test_2, dir_2) = results
    assert set(train_1["origin"]).issubset({"real", "synthetic"})
    assert set(train_1["source"]) | set(test_1["source"]) == set(HU14_SOURCES)
    assert compute_sha256(dir_1 / "train.csv") == compute_sha256(dir_2 / "train.csv")
    assert compute_sha256(dir_1 / "test.csv") == compute_sha256(dir_2 / "test.csv")
    pd.testing.assert_frame_equal(
        train_1.reset_index(drop=True), train_2.reset_index(drop=True)
    )
    pd.testing.assert_frame_equal(
        test_1.reset_index(drop=True), test_2.reset_index(drop=True)
    )
