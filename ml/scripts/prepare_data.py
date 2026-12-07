#!/usr/bin/env python3
"""
SMS Sentinel - Pipeline reproducible de ingeniería de datos.

Orquesta el descubrimiento automático de fuentes (`ml/scripts/sources/`),
limpieza y normalización de marcadores (`data_cleaning.py`), deduplicación
exacta y cuasi-duplicada (`data_dedup.py`), partición 80/20 estratificada por
grupo (`StratifiedGroupKFold`, `random_state=42`), validación de esquema
(`data_schema.py`) y generación de manifiesto (`ml/data/MANIFEST.md`).
"""

from __future__ import annotations

import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from ml.scripts.data_cleaning import clean_dataframe
from ml.scripts.data_dedup import deduplicate_dataframe, normalize_for_dedup
from ml.scripts.data_schema import COLUMNS, validate_schema
from ml.scripts.sources import discover_sources

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROCESSED_DIR = PROJECT_ROOT / "ml" / "data" / "processed"
DEFAULT_SOURCES_CONFIG = PROJECT_ROOT / "ml" / "data" / "sources.json"
DEFAULT_MANIFEST_PATH = PROJECT_ROOT / "ml" / "data" / "MANIFEST.md"
DEFAULT_CHALLENGE_DIR = PROJECT_ROOT / "ml" / "data" / "challenge"


def load_sources_config(
    config_path: Path | str = DEFAULT_SOURCES_CONFIG,
) -> dict[str, dict[str, Any]]:
    """Load source metadata (license, max_rows, enabled) from sources.json."""
    path = Path(config_path)
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as fh:
        payload = json.load(fh)
    return payload.get("sources", {})


def _load_challenge_normalized_texts(challenge_dir: Path | None) -> set[str]:
    """Collect normalized texts from challenge sets to prevent any overlap."""
    if challenge_dir is None or not challenge_dir.exists():
        return set()

    texts: set[str] = set()
    for filename in ("challenge_dev.csv", "challenge_final.csv"):
        path = challenge_dir / filename
        if path.exists():
            df = pd.read_csv(path)
            if "text" in df.columns:
                texts.update(df["text"].astype(str).map(normalize_for_dedup))
    return texts


def render_manifest(
    source_stats: list[dict[str, Any]],
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    challenge_dir: Path | None = DEFAULT_CHALLENGE_DIR,
) -> str:
    """Render ml/data/MANIFEST.md content matching the generated splits and sources."""
    total_raw = sum(item["raw_rows"] for item in source_stats)
    total_clean = len(train_df) + len(test_df)
    train_ham = int((train_df["label"] == "ham").sum())
    train_spam = int((train_df["label"] == "spam").sum())
    test_ham = int((test_df["label"] == "ham").sum())
    test_spam = int((test_df["label"] == "spam").sum())

    dev_count = 0
    final_count = 0
    if challenge_dir is not None:
        dev_path = challenge_dir / "challenge_dev.csv"
        final_path = challenge_dir / "challenge_final.csv"
        if dev_path.exists():
            dev_count = len(pd.read_csv(dev_path))
        if final_path.exists():
            final_count = len(pd.read_csv(final_path))

    source_lines = []
    for item in source_stats:
        cap = item["max_rows"] if item["max_rows"] is not None else "Sin tope"
        source_lines.append(
            f"| `{item['name']}` | {item['license']} | {cap} | {item['raw_rows']} | {item['processed_rows']} |"
        )
    sources_table = "\n".join(source_lines)

    return f"""# Manifiesto de Datos (`ml/data/`)

Este directorio centraliza los conjuntos de datos de **SMS Sentinel**, sus particiones reproducibles y los conjuntos de desafío aislados.

## 1. Inventario de Conjuntos

| Archivo | Split (`data_schema.py`) | Propósito | Regla de Uso |
| :--- | :--- | :--- | :--- |
| `ml/data/raw/sms_spanish.csv` | — | Corpus crudo original en español ({total_raw} registros crudos). | Solo lectura; fuente base para limpieza, deduplicación y partición. |
| `ml/data/processed/train.csv` | `train` | Partición de entrenamiento ({len(train_df)} filas: {train_ham} `ham`, {train_spam} `spam`). | Entrenamiento y validación cruzada (5-Fold Stratified CV). |
| `ml/data/processed/test.csv` | `test` | Partición holdout de prueba ({len(test_df)} filas: {test_ham} `ham`, {test_spam} `spam`). | Congelada para evaluación final; prohibido ajustar hiperparámetros sobre ella. |
| `ml/data/challenge/challenge_dev.csv` | `challenge_dev` | {dev_count} mensajes escritos a mano, incluyendo los 9 ejemplos de la interfaz web. | Medir mejoras de smishing actual y falsos positivos difíciles durante decisiones de ajuste (HU-16). |
| `ml/data/challenge/challenge_final.csv` | `challenge_final` | {final_count} mensajes escritos a mano de smishing moderno y `ham` difícil. | Evaluación única al cierre de HU-16; no usar durante sintonización de umbrales ni mezcla. |

## 2. Fuentes Registradas y Conteos ({total_clean} registros procesados)

| Fuente | Licencia | Tope | Filas Crudas | Filas Procesadas |
| :--- | :--- | :---: | :---: | :---: |
{sources_table}

## 3. Contrato de Esquema (`ml/scripts/data_schema.py`)

Los conjuntos procesados y de desafío cumplen estrictamente el contrato estándar:

* **Columnas:** `id`, `text`, `label`, `category`, `source`, `origin`, `country`, `group_key`, `split`.
* **Etiquetas (`LABELS`):** `ham`, `spam`.
* **Origen (`ORIGINS`):** `real`, `synthetic`.
* **Splits (`SPLITS`):** `train`, `test`, `challenge_dev`, `challenge_final`.

## 4. Reglas de Aislamiento y Cero Fuga

1. No existen textos duplicados exactos ni cuasi-duplicados tras `data_dedup.py`, y ningún `group_key` se divide entre `train.csv` y `test.csv`.
2. Ningún texto de `challenge_dev.csv` ni `challenge_final.csv` puede aparecer en `train.csv` o `test.csv`.
3. `challenge_dev.csv` y `challenge_final.csv` son disjuntos tanto en texto normalizado como en `group_key` e `id`.
4. La integridad y separación se verifican automáticamente mediante `pytest tests/test_challenge_set.py` y `pytest tests/test_data_integrity.py`.
"""


def prepare_splits(
    *,
    processed_dir: Path | str = DEFAULT_PROCESSED_DIR,
    sources_config_path: Path | str = DEFAULT_SOURCES_CONFIG,
    manifest_path: Path | str | None = DEFAULT_MANIFEST_PATH,
    challenge_dir: Path | str | None = DEFAULT_CHALLENGE_DIR,
    sources: list[ModuleType] | None = None,
    random_state: int = 42,
    n_splits: int = 5,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run full data engineering pipeline: discover, clean, deduplicate, group-split, validate, and write outputs."""
    config = load_sources_config(sources_config_path)
    discovered = sources if sources is not None else discover_sources()
    if not discovered:
        raise RuntimeError("No data source adapters were discovered.")

    frames: list[pd.DataFrame] = []
    raw_counts: dict[str, int] = {}
    source_meta: dict[str, dict[str, Any]] = {}

    for module in discovered:
        name = module.NAME
        cfg = config.get(name, {})
        if not cfg.get("enabled", True):
            continue

        df_src = module.load()
        max_rows = cfg.get("max_rows")
        if max_rows is not None:
            df_src = df_src.head(int(max_rows)).copy()

        raw_counts[name] = len(df_src)
        source_meta[name] = {
            "name": name,
            "license": cfg.get("license", "Unspecified"),
            "max_rows": max_rows,
            "raw_rows": len(df_src),
        }
        frames.append(df_src[COLUMNS])

    if not frames:
        raise RuntimeError("All discovered sources were disabled or empty.")

    combined = pd.concat(frames, ignore_index=True)
    cleaned = clean_dataframe(combined)

    challenge_path = Path(challenge_dir) if challenge_dir is not None else None
    challenge_texts = _load_challenge_normalized_texts(challenge_path)
    if challenge_texts:
        keep_mask = ~cleaned["text"].map(normalize_for_dedup).isin(challenge_texts)
        cleaned = cleaned.loc[keep_mask].reset_index(drop=True)

    deduped = deduplicate_dataframe(cleaned)

    sgkf = StratifiedGroupKFold(
        n_splits=n_splits, shuffle=True, random_state=random_state
    )
    train_idx, test_idx = next(
        sgkf.split(deduped, deduped["label"], deduped["group_key"])
    )

    train_df = deduped.iloc[train_idx].copy().reset_index(drop=True)
    test_df = deduped.iloc[test_idx].copy().reset_index(drop=True)
    train_df["split"] = "train"
    test_df["split"] = "test"

    train_df = train_df[COLUMNS]
    test_df = test_df[COLUMNS]

    validate_schema(train_df, allowed_splits=["train"])
    validate_schema(test_df, allowed_splits=["test"])

    out_dir = Path(processed_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    train_path = out_dir / "train.csv"
    test_path = out_dir / "test.csv"
    train_df.to_csv(train_path, index=False, encoding="utf-8")
    test_df.to_csv(test_path, index=False, encoding="utf-8")

    processed_counts = deduped["source"].value_counts().to_dict()
    source_stats = []
    for name, meta in source_meta.items():
        meta["processed_rows"] = int(processed_counts.get(name, 0))
        source_stats.append(meta)

    if manifest_path is not None:
        m_path = Path(manifest_path)
        m_path.parent.mkdir(parents=True, exist_ok=True)
        m_path.write_text(
            render_manifest(
                source_stats, train_df, test_df, challenge_dir=challenge_path
            ),
            encoding="utf-8",
        )

    print(
        f"[OK] Particiones generadas (random_state={random_state}, StratifiedGroupKFold n_splits={n_splits}):"
    )
    print(
        f"     -> Train: {len(train_df)} filas (ham={(train_df['label'] == 'ham').sum()}, spam={(train_df['label'] == 'spam').sum()})"
    )
    print(
        f"     -> Test : {len(test_df)} filas (ham={(test_df['label'] == 'ham').sum()}, spam={(test_df['label'] == 'spam').sum()})"
    )
    return train_df, test_df


if __name__ == "__main__":
    prepare_splits()
