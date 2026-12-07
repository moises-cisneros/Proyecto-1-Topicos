#!/usr/bin/env python3
"""Evaluación del modelo serializado sobre los conjuntos de desafío dev y final.

Reporta recall de spam, tasa de falsos positivos (FPR) y matriz de confusión
por conjunto sin tocar los conjuntos de entrenamiento ni de prueba holdout.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

from pipeline.models.evaluate import evaluate_model

DEFAULT_MODEL_PATH = Path("ml/models/spam_detector_pipeline.joblib")
CHALLENGE_DIR = Path("ml/data/challenge")
SPLIT_FILES: dict[str, Path] = {
    "dev": CHALLENGE_DIR / "challenge_dev.csv",
    "final": CHALLENGE_DIR / "challenge_final.csv",
}


def _compute_metrics_from_predictions(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    split_name: str,
) -> dict[str, Any]:
    """Calcula métricas de evaluación a partir de etiquetas reales y predichas."""
    cm = confusion_matrix(y_true, y_pred, labels=["ham", "spam"])
    tn, fp, fn, tp = int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1])
    fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0
    fnr = float(fn / (fn + tp)) if (fn + tp) > 0 else 0.0

    return {
        "model_name": split_name,
        "confusion_matrix": {
            "tn": tn,
            "fp": fp,
            "fn": fn,
            "tp": tp,
            "matrix": cm.tolist(),
        },
        "rates": {
            "false_positive_rate": round(fpr, 5),
            "false_negative_rate": round(fnr, 5),
        },
        "class_metrics": {
            "ham": {
                "precision": round(
                    float(
                        precision_score(
                            y_true, y_pred, pos_label="ham", zero_division=0
                        )
                    ),
                    4,
                ),
                "recall": round(
                    float(
                        recall_score(y_true, y_pred, pos_label="ham", zero_division=0)
                    ),
                    4,
                ),
                "f1_score": round(
                    float(f1_score(y_true, y_pred, pos_label="ham", zero_division=0)), 4
                ),
                "support": tn + fp,
            },
            "spam": {
                "precision": round(
                    float(
                        precision_score(
                            y_true, y_pred, pos_label="spam", zero_division=0
                        )
                    ),
                    4,
                ),
                "recall": round(
                    float(
                        recall_score(y_true, y_pred, pos_label="spam", zero_division=0)
                    ),
                    4,
                ),
                "f1_score": round(
                    float(f1_score(y_true, y_pred, pos_label="spam", zero_division=0)),
                    4,
                ),
                "support": tp + fn,
            },
        },
        "aggregate_metrics": {
            "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
            "f1_macro": round(
                float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4
            ),
            "f1_weighted": round(
                float(f1_score(y_true, y_pred, average="weighted", zero_division=0)), 4
            ),
        },
    }


def evaluate_split(
    pipeline: Any,
    csv_path: Path,
    split_name: str,
    threshold: float | None = None,
) -> dict[str, Any]:
    """Evalúa un pipeline serializado sobre un archivo CSV del conjunto de desafío."""
    if not csv_path.exists():
        raise FileNotFoundError(f"No se encontró el archivo de desafío: {csv_path}")

    df = pd.read_csv(csv_path)
    if "text" not in df.columns or "label" not in df.columns:
        raise ValueError(
            f"El archivo {csv_path} debe contener las columnas 'text' y 'label'."
        )

    texts = df["text"].astype(str)
    labels = df["label"].astype(str).str.strip().str.lower()

    if threshold is None:
        raw_metrics = evaluate_model(pipeline, texts, labels, model_name=split_name)
    else:
        if not 0.0 <= threshold <= 1.0:
            raise ValueError(
                f"El umbral debe estar entre 0.0 y 1.0, recibido: {threshold}"
            )
        probs = pipeline.predict_proba(texts)
        classes = list(pipeline.classes_)
        spam_idx = classes.index("spam")
        y_pred = np.where(probs[:, spam_idx] >= threshold, "spam", "ham")
        raw_metrics = _compute_metrics_from_predictions(
            np.array(labels), y_pred, split_name
        )

    return {
        "split": split_name,
        "path": str(csv_path),
        "total_samples": int(len(df)),
        "spam_recall": raw_metrics["class_metrics"]["spam"]["recall"],
        "false_positive_rate": raw_metrics["rates"]["false_positive_rate"],
        "spam_precision": raw_metrics["class_metrics"]["spam"]["precision"],
        "spam_f1": raw_metrics["class_metrics"]["spam"]["f1_score"],
        "ham_recall": raw_metrics["class_metrics"]["ham"]["recall"],
        "accuracy": raw_metrics["aggregate_metrics"]["accuracy"],
        "f1_macro": raw_metrics["aggregate_metrics"]["f1_macro"],
        "confusion_matrix": raw_metrics["confusion_matrix"],
    }


def evaluate_challenge(
    model_path: Path = DEFAULT_MODEL_PATH,
    splits: list[str] | None = None,
    threshold: float | None = None,
) -> dict[str, Any]:
    """Carga el modelo .joblib y evalúa los conjuntos de desafío solicitados."""
    if not model_path.exists():
        raise FileNotFoundError(
            f"No se encontró el modelo serializado en: {model_path}"
        )

    selected_splits = ["dev", "final"] if splits is None else splits
    pipeline = joblib.load(model_path)

    split_results: dict[str, Any] = {}
    for key in selected_splits:
        if key not in SPLIT_FILES:
            raise ValueError(
                f"Split inválido '{key}'. Valores permitidos: {sorted(SPLIT_FILES)}"
            )
        split_name = f"challenge_{key}"
        split_results[split_name] = evaluate_split(
            pipeline=pipeline,
            csv_path=SPLIT_FILES[key],
            split_name=split_name,
            threshold=threshold,
        )

    return {
        "model_path": str(model_path),
        "threshold": threshold if threshold is not None else 0.5,
        "splits": split_results,
    }


def format_report(results: dict[str, Any]) -> str:
    """Formatea un resumen legible con recall de spam y tasa de falsos positivos por conjunto."""
    lines = [
        f"Evaluación de Desafío | Modelo: {results['model_path']} | Umbral: {results['threshold']:.2f}",
        "-" * 72,
    ]
    for split_name, metrics in results["splits"].items():
        cm = metrics["confusion_matrix"]
        lines.append(
            f"[{split_name}] muestras={metrics['total_samples']} | "
            f"spam_recall={metrics['spam_recall']:.4f} | "
            f"fpr={metrics['false_positive_rate']:.5f} | "
            f"f1_macro={metrics['f1_macro']:.4f} | "
            f"accuracy={metrics['accuracy']:.4f} | "
            f"TP={cm['tp']} FP={cm['fp']} TN={cm['tn']} FN={cm['fn']}"
        )
    return "\n".join(lines)


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evalúa el modelo .joblib sobre los conjuntos de desafío dev y final."
    )
    parser.add_argument(
        "--model",
        type=Path,
        default=DEFAULT_MODEL_PATH,
        help="Ruta al archivo .joblib del pipeline entrenado.",
    )
    parser.add_argument(
        "--split",
        choices=["dev", "final", "both"],
        default="both",
        help="Conjunto de desafío a evaluar (dev, final o both).",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="Umbral opcional de probabilidad para clasificar como spam (0.0 a 1.0).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Imprime los resultados en formato JSON.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    splits = ["dev", "final"] if args.split == "both" else [args.split]
    results = evaluate_challenge(
        model_path=args.model,
        splits=splits,
        threshold=args.threshold,
    )
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        print(format_report(results))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
