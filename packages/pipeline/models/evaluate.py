"""Módulo de evaluación integral, métricas de clasificación y diagnóstico cualitativo de errores.

Implementa los estándares técnicos de benchmarking para SMS Sentinel:
- Matriz de confusión desglosada (TP, FP, TN, FN).
- Métricas por clase (ham y spam), con especial énfasis en la Tasa de Falsos Positivos (FPR).
- Métricas agregadas (Macro F1, Weighted F1, Accuracy).
- Análisis cualitativo programático de muestras mal clasificadas (FP y FN) con diagnóstico técnico.
"""

from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline


def _predict_with_threshold(
    pipeline: Pipeline,
    X: pd.Series | list[str],
    threshold: float | None = None,
) -> np.ndarray:
    """Genera predicciones aplicando un umbral de probabilidad sobre la clase 'spam' si se especifica."""
    if threshold is not None:
        if not 0.0 <= threshold <= 1.0:
            raise ValueError(
                f"El umbral debe estar entre 0.0 y 1.0, recibido: {threshold}"
            )
        classifier = (
            pipeline.named_steps.get("classifier")
            if hasattr(pipeline, "named_steps")
            else None
        )
        if hasattr(pipeline, "predict_proba") and (
            classifier is None or hasattr(classifier, "predict_proba")
        ):
            classes = list(pipeline.classes_)
            if "spam" in classes:
                probs = pipeline.predict_proba(X)
                spam_idx = classes.index("spam")
                return np.where(probs[:, spam_idx] >= threshold, "spam", "ham")
    return np.array(pipeline.predict(X))


def evaluate_model(
    pipeline: Pipeline,
    X_test: pd.Series | list[str],
    y_test: pd.Series | list[str],
    model_name: str = "Model",
    threshold: float | None = None,
) -> dict[str, Any]:
    """Evalúa un pipeline entrenado sobre el conjunto de test holdout.

    Calcula matriz de confusión, métricas a nivel de clase y métricas agregadas.

    Retorna:
        Diccionario serializable con las métricas detalladas.
    """
    y_test_arr = np.array(y_test)
    y_pred = _predict_with_threshold(pipeline, X_test, threshold=threshold)

    # Matriz de confusión asumiendo etiquetas ['ham', 'spam']
    # labels order: ['ham', 'spam'] -> TN: ham predicho ham, FP: ham predicho spam, FN: spam predicho ham, TP: spam predicho spam
    cm = confusion_matrix(y_test_arr, y_pred, labels=["ham", "spam"])
    tn, fp, fn, tp = int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1])

    # Tasa de Falsos Positivos (FPR) = FP / (FP + TN)
    fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0

    # Métricas por clase
    precision_ham = float(
        precision_score(y_test_arr, y_pred, pos_label="ham", zero_division=0)
    )
    recall_ham = float(
        recall_score(y_test_arr, y_pred, pos_label="ham", zero_division=0)
    )
    f1_ham = float(f1_score(y_test_arr, y_pred, pos_label="ham", zero_division=0))

    precision_spam = float(
        precision_score(y_test_arr, y_pred, pos_label="spam", zero_division=0)
    )
    recall_spam = float(
        recall_score(y_test_arr, y_pred, pos_label="spam", zero_division=0)
    )
    f1_spam = float(f1_score(y_test_arr, y_pred, pos_label="spam", zero_division=0))

    # Métricas globales
    acc = float(accuracy_score(y_test_arr, y_pred))
    f1_macro = float(f1_score(y_test_arr, y_pred, average="macro", zero_division=0))
    f1_weighted = float(
        f1_score(y_test_arr, y_pred, average="weighted", zero_division=0)
    )

    return {
        "model_name": model_name,
        "confusion_matrix": {
            "tn": tn,
            "fp": fp,
            "fn": fn,
            "tp": tp,
            "matrix": cm.tolist(),
        },
        "rates": {
            "false_positive_rate": round(fpr, 5),
            "false_negative_rate": round(
                float(fn / (fn + tp)) if (fn + tp) > 0 else 0.0, 5
            ),
        },
        "class_metrics": {
            "ham": {
                "precision": round(precision_ham, 4),
                "recall": round(recall_ham, 4),
                "f1_score": round(f1_ham, 4),
                "support": tn + fp,
            },
            "spam": {
                "precision": round(precision_spam, 4),
                "recall": round(recall_spam, 4),
                "f1_score": round(f1_spam, 4),
                "support": tp + fn,
            },
        },
        "aggregate_metrics": {
            "accuracy": round(acc, 4),
            "f1_macro": round(f1_macro, 4),
            "f1_weighted": round(f1_weighted, 4),
        },
    }


def perform_qualitative_error_analysis(
    pipeline: Pipeline,
    X_test: pd.Series | list[str],
    y_test: pd.Series | list[str],
    max_samples: int = 5,
    threshold: float | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Extrae y diagnostica cualitativamente falsos positivos y falsos negativos.

    Analiza:
    - Falsos Positivos (legítimos clasificados como spam).
    - Falsos Negativos (spam/phishing clasificados como ham).

    Provee una categorización técnica de la causa probable.
    """
    X_list = list(X_test)
    y_list = list(y_test)
    y_pred = list(_predict_with_threshold(pipeline, X_list, threshold=threshold))

    classifier = pipeline.named_steps.get("classifier")
    has_proba = hasattr(classifier, "predict_proba")
    probas = pipeline.predict_proba(X_list) if has_proba else None
    classes = list(pipeline.classes_) if has_proba else []

    false_positives: list[dict[str, Any]] = []
    false_negatives: list[dict[str, Any]] = []

    for idx, (text, true_lbl, pred_lbl) in enumerate(zip(X_list, y_list, y_pred)):
        prob_spam = 0.0
        if probas is not None and "spam" in classes:
            prob_spam = float(probas[idx][classes.index("spam")])

        if true_lbl == "ham" and pred_lbl == "spam":
            diagnosis = _diagnose_false_positive(text)
            false_positives.append(
                {
                    "sample_index": idx,
                    "text": text,
                    "true_label": true_lbl,
                    "predicted_label": pred_lbl,
                    "spam_probability": round(prob_spam, 4),
                    "diagnosis": diagnosis,
                }
            )
        elif true_lbl == "spam" and pred_lbl == "ham":
            diagnosis = _diagnose_false_negative(text)
            false_negatives.append(
                {
                    "sample_index": idx,
                    "text": text,
                    "true_label": true_lbl,
                    "predicted_label": pred_lbl,
                    "spam_probability": round(prob_spam, 4),
                    "diagnosis": diagnosis,
                }
            )

    return {
        "false_positives": false_positives[:max_samples],
        "false_negatives": false_negatives[:max_samples],
        "total_false_positives": len(false_positives),
        "total_false_negatives": len(false_negatives),
    }


def _diagnose_false_positive(text: str) -> str:
    """Diagnóstico heurístico para falsos positivos."""
    lower = text.lower()
    if any(
        k in lower
        for k in [
            "urgente",
            "premio",
            "cuenta",
            "aviso",
            "banco",
            "transferencia",
            "ahora",
        ]
    ):
        return "Presencia de términos de urgencia o financieros en contexto legítimo (ambigüedad léxica)."
    if any(k in lower for k in ["http", "www", ".com", ".es"]):
        return "Presencia de enlace URL o web compartida en comunicación personal legítima."
    if len(text.split()) < 4:
        return "Mensaje excesivamente breve con escasez de señal contextual (sparsity)."
    return "Léxico atípico que colisiona con la distribución frecuencial de términos de spam."


def _diagnose_false_negative(text: str) -> str:
    """Diagnóstico heurístico para falsos negativos."""
    lower = text.lower()
    if len(text.split()) < 5:
        return "Texto excesivamente conciso que evade filtros TF-IDF por baja densidad léxica."
    if any(k in lower for k in ["hola", "buenos dias", "estimado", "amigo"]):
        return "Fraseo deceptivo con fórmulas de cortesía que enmascaran el vector de phishing."
    if any(c.isdigit() for c in text):
        return "Cargas útiles numéricas o códigos únicos sin términos léxicos explícitos de spam."
    return "Vocabulario de spam sutil o modismos no capturados en el vocabulario entrenado."


def format_metrics_table(evaluation_results: list[dict[str, Any]]) -> pd.DataFrame:
    """Genera una tabla comparativa a partir de múltiples resultados de evaluación."""
    rows = []
    for res in evaluation_results:
        cm = res["confusion_matrix"]
        cm_str = f"TN:{cm['tn']} FP:{cm['fp']} FN:{cm['fn']} TP:{cm['tp']}"
        rows.append(
            {
                "Modelo": res["model_name"],
                "Accuracy": res["aggregate_metrics"]["accuracy"],
                "F1-Macro": res["aggregate_metrics"]["f1_macro"],
                "F1-Weighted": res["aggregate_metrics"]["f1_weighted"],
                "Ham F1": res["class_metrics"]["ham"]["f1_score"],
                "Spam Precision": res["class_metrics"]["spam"]["precision"],
                "Spam Recall": res["class_metrics"]["spam"]["recall"],
                "Spam F1": res["class_metrics"]["spam"]["f1_score"],
                "FPR (FP/N)": res["rates"]["false_positive_rate"],
                "Matriz Confusión": cm_str,
            }
        )
    return pd.DataFrame(rows)


def cross_validate_model(
    pipeline: Pipeline,
    X: pd.Series | list[str],
    y: pd.Series | list[str],
    cv_folds: int = 5,
    random_state: int = 42,
    model_name: str = "Model",
    threshold: float | None = None,
) -> dict[str, Any]:
    """Ejecuta validación cruzada estratificada y calcula media y desviación estándar por métrica."""
    X_series = pd.Series(list(X))
    y_series = pd.Series(list(y))

    min_class_count = int(y_series.value_counts().min())
    effective_folds = min(cv_folds, min_class_count)
    if effective_folds < 2:
        raise ValueError(
            f"Se requieren al menos 2 muestras por clase para validación cruzada (mínimo observado: {min_class_count})."
        )

    skf = StratifiedKFold(
        n_splits=effective_folds, shuffle=True, random_state=random_state
    )
    fold_metrics: dict[str, list[float]] = {
        "accuracy": [],
        "f1_macro": [],
        "f1_weighted": [],
        "ham_precision": [],
        "ham_recall": [],
        "ham_f1": [],
        "spam_precision": [],
        "spam_recall": [],
        "spam_f1": [],
        "false_positive_rate": [],
    }

    for train_idx, val_idx in skf.split(X_series, y_series):
        fold_pipe = clone(pipeline)
        fold_pipe.fit(X_series.iloc[train_idx], y_series.iloc[train_idx])
        res = evaluate_model(
            fold_pipe,
            X_series.iloc[val_idx],
            y_series.iloc[val_idx],
            model_name=model_name,
            threshold=threshold,
        )
        fold_metrics["accuracy"].append(res["aggregate_metrics"]["accuracy"])
        fold_metrics["f1_macro"].append(res["aggregate_metrics"]["f1_macro"])
        fold_metrics["f1_weighted"].append(res["aggregate_metrics"]["f1_weighted"])
        fold_metrics["ham_precision"].append(res["class_metrics"]["ham"]["precision"])
        fold_metrics["ham_recall"].append(res["class_metrics"]["ham"]["recall"])
        fold_metrics["ham_f1"].append(res["class_metrics"]["ham"]["f1_score"])
        fold_metrics["spam_precision"].append(res["class_metrics"]["spam"]["precision"])
        fold_metrics["spam_recall"].append(res["class_metrics"]["spam"]["recall"])
        fold_metrics["spam_f1"].append(res["class_metrics"]["spam"]["f1_score"])
        fold_metrics["false_positive_rate"].append(res["rates"]["false_positive_rate"])

    summary = {
        metric_name: {
            "mean": round(float(np.mean(values)), 4),
            "std": round(float(np.std(values, ddof=0)), 4),
        }
        for metric_name, values in fold_metrics.items()
    }

    return {
        "cv_folds": effective_folds,
        "random_state": random_state,
        "model_name": model_name,
        "metrics": summary,
    }
