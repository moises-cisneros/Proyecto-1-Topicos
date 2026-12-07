#!/usr/bin/env python3
"""Pruebas unitarias para los conjuntos de desafío (HU-15).

Valida esquema, ausencia de nulos, inclusión de los 9 ejemplos web,
división dev/final y cero solapamiento de textos con train y test.
"""

import json
from pathlib import Path

import pandas as pd

from ml.scripts.data_schema import COLUMNS, LABELS, ORIGINS, SPLITS

ROOT = Path(__file__).resolve().parent.parent
CHALLENGE_DEV_PATH = ROOT / "ml/data/challenge/challenge_dev.csv"
CHALLENGE_FINAL_PATH = ROOT / "ml/data/challenge/challenge_final.csv"
TRAIN_PATH = ROOT / "ml/data/processed/train.csv"
TEST_PATH = ROOT / "ml/data/processed/test.csv"
WEB_SAMPLES_PATH = ROOT / "resources/example/samples.json"


def _normalized_texts(series: pd.Series) -> set[str]:
    return {str(text).strip().lower() for text in series}


def test_challenge_files_exist_and_non_empty():
    assert CHALLENGE_DEV_PATH.is_file(), f"Falta {CHALLENGE_DEV_PATH}"
    assert CHALLENGE_FINAL_PATH.is_file(), f"Falta {CHALLENGE_FINAL_PATH}"

    dev_df = pd.read_csv(CHALLENGE_DEV_PATH)
    final_df = pd.read_csv(CHALLENGE_FINAL_PATH)
    assert len(dev_df) >= 15, (
        f"challenge_dev debe tener al menos 15 filas, tiene {len(dev_df)}"
    )
    assert len(final_df) >= 15, (
        f"challenge_final debe tener al menos 15 filas, tiene {len(final_df)}"
    )


def test_challenge_schema_matches_contract():
    for path, expected_split in [
        (CHALLENGE_DEV_PATH, "challenge_dev"),
        (CHALLENGE_FINAL_PATH, "challenge_final"),
    ]:
        df = pd.read_csv(path)
        assert list(df.columns) == COLUMNS, (
            f"Esquema inválido en {path}: {list(df.columns)}"
        )
        assert df.isnull().sum().sum() == 0, f"Valores nulos detectados en {path}"
        assert (df["text"].astype(str).str.strip() == "").sum() == 0, (
            f"Textos vacíos en {path}"
        )
        assert set(df["label"]).issubset(set(LABELS)), f"Etiquetas inválidas en {path}"
        assert set(df["origin"]).issubset(set(ORIGINS)), f"Orígenes inválidos en {path}"
        assert set(df["split"]).issubset(set(SPLITS)), f"Splits inválidos en {path}"
        assert set(df["split"]) == {expected_split}, (
            f"Columna split inesperada en {path}"
        )


def test_challenge_dev_and_final_have_both_classes():
    for path in (CHALLENGE_DEV_PATH, CHALLENGE_FINAL_PATH):
        df = pd.read_csv(path)
        assert set(df["label"]) == {"ham", "spam"}, f"Faltan clases en {path}"


def test_challenge_ids_and_group_keys_disjoint():
    dev_df = pd.read_csv(CHALLENGE_DEV_PATH)
    final_df = pd.read_csv(CHALLENGE_FINAL_PATH)

    assert dev_df["id"].is_unique, "IDs duplicados en challenge_dev"
    assert final_df["id"].is_unique, "IDs duplicados en challenge_final"
    assert set(dev_df["id"]).isdisjoint(set(final_df["id"])), (
        "IDs compartidos entre dev y final"
    )
    assert set(dev_df["group_key"]).isdisjoint(set(final_df["group_key"])), (
        "group_key compartidos entre dev y final"
    )


def test_challenge_has_no_overlap_with_train_or_test():
    dev_texts = _normalized_texts(pd.read_csv(CHALLENGE_DEV_PATH)["text"])
    final_texts = _normalized_texts(pd.read_csv(CHALLENGE_FINAL_PATH)["text"])
    train_texts = _normalized_texts(pd.read_csv(TRAIN_PATH)["text"])
    test_texts = _normalized_texts(pd.read_csv(TEST_PATH)["text"])

    assert dev_texts.isdisjoint(train_texts), (
        "challenge_dev comparte textos con train.csv"
    )
    assert dev_texts.isdisjoint(test_texts), (
        "challenge_dev comparte textos con test.csv"
    )
    assert final_texts.isdisjoint(train_texts), (
        "challenge_final comparte textos con train.csv"
    )
    assert final_texts.isdisjoint(test_texts), (
        "challenge_final comparte textos con test.csv"
    )
    assert dev_texts.isdisjoint(final_texts), (
        "challenge_dev y challenge_final comparten textos"
    )


def test_challenge_includes_all_nine_web_samples():
    with WEB_SAMPLES_PATH.open(encoding="utf-8") as fh:
        payload = json.load(fh)

    expected_web = {payload["default_forensic_sample"].strip(): "spam"}
    for item in payload["samples"]:
        expected_web[item["text"].strip()] = item["type"]

    assert len(expected_web) == 9, (
        f"Se esperaban 9 ejemplos web únicos, encontrados {len(expected_web)}"
    )

    dev_df = pd.read_csv(CHALLENGE_DEV_PATH)
    dev_map = {str(row["text"]).strip(): row["label"] for _, row in dev_df.iterrows()}

    for text, expected_label in expected_web.items():
        assert text in dev_map, f"Falta ejemplo web en challenge_dev: {text[:60]}..."
        assert dev_map[text] == expected_label, (
            f"Etiqueta incorrecta para ejemplo web: {text[:60]}..."
        )
