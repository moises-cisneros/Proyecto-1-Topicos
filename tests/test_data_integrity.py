#!/usr/bin/env python3
"""
SMS Sentinel - Pruebas Automatizadas de Integridad de Datos (tests/test_data_integrity.py)
Valida la consistencia estructural del dataset crudo, el esquema estándar de 9 columnas,
ausencia de duplicados y fugas entre train/test, ratio 80/20 estratificado por grupo
y consistencia del manifiesto ml/data/MANIFEST.md.
"""

import os
from pathlib import Path

import pandas as pd

from ml.scripts.data_schema import COLUMNS, validate_schema

RAW_DATA_PATH = "ml/data/raw/sms_spanish.csv"
TRAIN_DATA_PATH = "ml/data/processed/train.csv"
TEST_DATA_PATH = "ml/data/processed/test.csv"
MANIFEST_PATH = Path("ml/data/MANIFEST.md")


def test_raw_dataset_exists_and_populated():
    """Verifica que el dataset crudo exista y contenga el volumen minimo esperado."""
    assert os.path.exists(RAW_DATA_PATH), f"No existe el archivo crudo: {RAW_DATA_PATH}"
    df = pd.read_csv(RAW_DATA_PATH)
    assert len(df) >= 5000, (
        f"Se esperaban al menos 5000 registros, encontrados: {len(df)}"
    )


def test_raw_dataset_schema():
    """Verifica que el esquema crudo contenga exactamente las columnas 'label' y 'text'."""
    df = pd.read_csv(RAW_DATA_PATH)
    expected_cols = {"label", "text"}
    assert set(df.columns) == expected_cols, (
        f"Columnas esperadas: {expected_cols}, obtenidas: {set(df.columns)}"
    )


def test_raw_dataset_no_nulls():
    """Verifica la ausencia total de valores nulos o vacios en el dataset crudo."""
    df = pd.read_csv(RAW_DATA_PATH)
    null_counts = df.isnull().sum()
    assert null_counts["label"] == 0, (
        f"Existen {null_counts['label']} nulos en la columna 'label'"
    )
    assert null_counts["text"] == 0, (
        f"Existen {null_counts['text']} nulos en la columna 'text'"
    )

    empty_texts = df["text"].astype(str).str.strip().eq("").sum()
    assert empty_texts == 0, f"Se encontraron {empty_texts} textos en blanco"


def test_raw_dataset_labels_valid():
    """Verifica que las etiquetas crudas sean exclusivamente binarias: 'ham' o 'spam'."""
    df = pd.read_csv(RAW_DATA_PATH)
    unique_labels = set(df["label"].unique())
    assert unique_labels == {"ham", "spam"}, (
        f"Etiquetas invalidas detectadas: {unique_labels}"
    )


def test_processed_splits_exist():
    """Verifica que los archivos particionados train.csv y test.csv existan."""
    assert os.path.exists(TRAIN_DATA_PATH), (
        f"No existe el archivo de entrenamiento: {TRAIN_DATA_PATH}"
    )
    assert os.path.exists(TEST_DATA_PATH), (
        f"No existe el archivo de prueba: {TEST_DATA_PATH}"
    )


def test_processed_splits_schema_and_no_nulls():
    """Verifica que train.csv y test.csv cumplan el contrato de 9 columnas sin nulos."""
    train_df = pd.read_csv(TRAIN_DATA_PATH)
    test_df = pd.read_csv(TEST_DATA_PATH)

    assert list(train_df.columns) == COLUMNS
    assert list(test_df.columns) == COLUMNS
    validate_schema(train_df, allowed_splits=["train"])
    validate_schema(test_df, allowed_splits=["test"])


def test_processed_splits_no_duplicates_or_leakage():
    """Verifica que no existan textos duplicados ni fuga por texto o group_key entre train y test."""
    train_df = pd.read_csv(TRAIN_DATA_PATH)
    test_df = pd.read_csv(TEST_DATA_PATH)

    assert train_df["text"].is_unique, "Existen textos duplicados dentro de train.csv"
    assert test_df["text"].is_unique, "Existen textos duplicados dentro de test.csv"

    train_texts = set(train_df["text"])
    test_texts = set(test_df["text"])
    assert train_texts.isdisjoint(test_texts), (
        "Fuga de datos: textos compartidos entre train y test"
    )

    train_groups = set(train_df["group_key"])
    test_groups = set(test_df["group_key"])
    assert train_groups.isdisjoint(test_groups), (
        "Fuga de datos: group_key compartidos entre train y test"
    )


def test_split_ratio_80_20():
    """Verifica que la particion cumpla con 80% train y 20% test dentro de tolerancia por grupo."""
    train_df = pd.read_csv(TRAIN_DATA_PATH)
    test_df = pd.read_csv(TEST_DATA_PATH)

    total = len(train_df) + len(test_df)
    test_ratio = len(test_df) / total
    train_ratio = len(train_df) / total

    assert 0.18 <= test_ratio <= 0.22, f"Ratio de test fuera de rango: {test_ratio:.4f}"
    assert 0.78 <= train_ratio <= 0.82, (
        f"Ratio de train fuera de rango: {train_ratio:.4f}"
    )


def test_stratification_balance():
    """Verifica que la proporcion de clases se mantenga consistente entre train y test."""
    train_df = pd.read_csv(TRAIN_DATA_PATH)
    test_df = pd.read_csv(TEST_DATA_PATH)

    train_spam_prop = (train_df["label"] == "spam").mean()
    test_spam_prop = (test_df["label"] == "spam").mean()

    diff = abs(train_spam_prop - test_spam_prop)
    assert diff < 0.01, (
        f"Diferencia de estratificacion excesiva: {diff:.4f} ({train_spam_prop:.4f} vs {test_spam_prop:.4f})"
    )


def test_manifest_matches_processed_counts():
    """Verifica que ml/data/MANIFEST.md refleje las fuentes, licencias y conteos reales."""
    assert MANIFEST_PATH.is_file(), f"Falta {MANIFEST_PATH}"
    manifest_text = MANIFEST_PATH.read_text(encoding="utf-8")

    train_df = pd.read_csv(TRAIN_DATA_PATH)
    test_df = pd.read_csv(TEST_DATA_PATH)
    total_processed = len(train_df) + len(test_df)

    assert str(len(train_df)) in manifest_text
    assert str(len(test_df)) in manifest_text
    assert str(total_processed) in manifest_text
    assert "sms_spanish" in manifest_text
    assert "CC BY 4.0" in manifest_text
