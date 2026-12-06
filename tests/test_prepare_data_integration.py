#!/usr/bin/env python3
"""Integration tests for multi-source discovery, per-source caps, and prepare_data (HU-14)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from ml.scripts import prepare_data
from ml.scripts.data_schema import COLUMNS, LABELS, ORIGINS, SPLITS
from ml.scripts.download_sources import compute_sha256
from ml.scripts.sources import imc25, load_configured_sources, synthetic_bo, tanaos

ROOT = Path(__file__).resolve().parent.parent
CHALLENGE_DEV_PATH = ROOT / "ml/data/challenge/challenge_dev.csv"
CHALLENGE_FINAL_PATH = ROOT / "ml/data/challenge/challenge_final.csv"


def test_all_source_adapters_conform_to_schema_and_preserve_provenance():
    expected = [
        (imc25, "imc25", "real"),
        (tanaos, "tanaos", "synthetic"),
        (synthetic_bo, "synthetic_bo", "synthetic"),
    ]
    for module, expected_name, expected_origin in expected:
        assert module.NAME == expected_name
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
    combined = load_configured_sources()
    source_texts = {str(t).strip().lower() for t in combined["text"]}

    for challenge_path in (CHALLENGE_DEV_PATH, CHALLENGE_FINAL_PATH):
        challenge_df = pd.read_csv(challenge_path)
        challenge_texts = {str(t).strip().lower() for t in challenge_df["text"]}
        assert source_texts.isdisjoint(challenge_texts), (
            f"Leakage detected between configured sources and {challenge_path.name}"
        )


def test_per_source_caps_enforced_and_reproducible(tmp_path: Path):
    caps = {"imc25": 6, "tanaos": 8, "synthetic_bo": 20}
    config_payload = {
        "version": "1.0",
        "random_state": 42,
        "sources": [
            {
                "name": "imc25",
                "adapter": "ml.scripts.sources.imc25",
                "raw_path": "ml/data/raw/imc25/imc25_es.csv",
                "max_rows": caps["imc25"],
            },
            {
                "name": "tanaos",
                "adapter": "ml.scripts.sources.tanaos",
                "raw_path": "ml/data/raw/tanaos/tanaos_es.csv",
                "max_rows": caps["tanaos"],
            },
            {
                "name": "synthetic_bo",
                "adapter": "ml.scripts.sources.synthetic_bo",
                "raw_path": "ml/data/raw/synthetic_bo/synthetic_bo.csv",
                "max_rows": caps["synthetic_bo"],
            },
        ],
    }
    cfg_path = tmp_path / "sources.json"
    cfg_path.write_text(json.dumps(config_payload), encoding="utf-8")

    df1 = load_configured_sources(config_path=cfg_path, random_state=42)
    df2 = load_configured_sources(config_path=cfg_path, random_state=42)

    pd.testing.assert_frame_equal(df1, df2)
    for source_name, cap in caps.items():
        count = (df1["source"] == source_name).sum()
        assert 0 < count <= cap, f"Source '{source_name}' exceeded cap {cap}: got {count}"


def test_prepare_splits_reproducible_with_multisource_mix(tmp_path: Path, monkeypatch):
    combined = load_configured_sources(random_state=42)
    raw_csv = tmp_path / "combined_raw.csv"
    combined.to_csv(raw_csv, index=False, encoding="utf-8")

    out_dir_1 = tmp_path / "processed_1"
    monkeypatch.setattr(prepare_data, "PROCESSED_DIR", str(out_dir_1))
    monkeypatch.setattr(prepare_data, "TRAIN_PATH", str(out_dir_1 / "train.csv"))
    monkeypatch.setattr(prepare_data, "TEST_PATH", str(out_dir_1 / "test.csv"))
    train_1, test_1 = prepare_data.prepare_splits(raw_path=str(raw_csv), random_state=42)

    out_dir_2 = tmp_path / "processed_2"
    monkeypatch.setattr(prepare_data, "PROCESSED_DIR", str(out_dir_2))
    monkeypatch.setattr(prepare_data, "TRAIN_PATH", str(out_dir_2 / "train.csv"))
    monkeypatch.setattr(prepare_data, "TEST_PATH", str(out_dir_2 / "test.csv"))
    train_2, test_2 = prepare_data.prepare_splits(raw_path=str(raw_csv), random_state=42)

    assert len(train_1) + len(test_1) == len(combined)
    assert set(train_1["origin"]).issubset({"real", "synthetic"})
    assert compute_sha256(out_dir_1 / "train.csv") == compute_sha256(out_dir_2 / "train.csv")
    assert compute_sha256(out_dir_1 / "test.csv") == compute_sha256(out_dir_2 / "test.csv")
    pd.testing.assert_frame_equal(train_1.reset_index(drop=True), train_2.reset_index(drop=True))
    pd.testing.assert_frame_equal(test_1.reset_index(drop=True), test_2.reset_index(drop=True))
