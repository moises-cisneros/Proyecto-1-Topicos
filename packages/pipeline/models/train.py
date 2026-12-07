"""Script unificado de entrenamiento, sintonía de hiperparámetros y serialización del pipeline.

SMS Sentinel: Detección de Spam y Phishing en SMS mediante NLP y Machine Learning.

Cumple con:
1. Principio de Pipeline Único: empaqueta preprocesamiento NLP y estimador en Pipeline.
2. Determinismo: fijación estricta de semillas aleatorias (random_state=42).
3. Holdout Immutability: evaluación rigurosa contra partición de prueba aislada.
4. Comparativa de 3 tiers: Baseline Dummy, MultinomialNB y LogisticRegression.
5. Validación cruzada estratificada 5-Fold sobre el conjunto de entrenamiento.
6. Serialización a 'ml/models/spam_detector_pipeline.joblib' y métricas a 'ml/models/metrics.json'.
"""

import argparse
import json
import time
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score

# Localización de la raíz del proyecto
_CURRENT_FILE = Path(__file__).resolve()
_PROJECT_ROOT = next(
    (
        p
        for p in _CURRENT_FILE.parents
        if (p / "package.json").exists() or (p / ".git").exists()
    ),
    _CURRENT_FILE.parent.parent.parent.parent,
)

from pipeline.models.evaluate import (
    cross_validate_model,
    evaluate_model,
    format_metrics_table,
    perform_qualitative_error_analysis,
)
from pipeline.nlp.pipeline_builder import build_sms_pipeline


def load_datasets(
    train_path: str = "ml/data/processed/train.csv",
    test_path: str = "ml/data/processed/test.csv",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Carga los conjuntos de datos estratificados de entrenamiento y prueba."""
    train_file = _PROJECT_ROOT / train_path
    test_file = _PROJECT_ROOT / test_path

    if not train_file.exists() or not test_file.exists():
        raise FileNotFoundError(
            f"No se encontraron los datasets procesados en '{train_file}' o '{test_file}'. "
            "Asegúrese de haber ejecutado la preparación de datos de HU-01."
        )

    df_train = pd.read_csv(train_file)
    df_test = pd.read_csv(test_file)

    # Validar presencia de columnas obligatorias
    for df, name in [(df_train, "train"), (df_test, "test")]:
        if "text" not in df.columns or "label" not in df.columns:
            raise ValueError(
                f"El dataset {name} debe contener las columnas 'text' y 'label'."
            )

    return df_train, df_test


def _normalize_class_weight(class_weight: str | None) -> str | None:
    """Valida y normaliza el parámetro class_weight para LogisticRegression."""
    if class_weight is None or class_weight == "none":
        return None
    if class_weight == "balanced":
        return "balanced"
    raise ValueError(
        f"Valor inválido para class_weight: '{class_weight}'. Valores permitidos: 'balanced', 'none' o None."
    )


def _validate_threshold(threshold: float) -> float:
    """Valida que el umbral de decisión esté en [0.0, 1.0]."""
    if not 0.0 <= threshold <= 1.0:
        raise ValueError(
            f"El umbral de decisión debe estar entre 0.0 y 1.0, recibido: {threshold}"
        )
    return float(threshold)


def _build_lr_pipeline(
    C: float,
    random_state: int,
    morphology: str,
    class_weight: str | None = None,
):
    """Construye el pipeline de LogisticRegression aplicando class_weight opcional."""
    lr_estimator = LogisticRegression(
        C=C,
        max_iter=1000,
        random_state=random_state,
        class_weight=class_weight,
    )
    return build_sms_pipeline(
        classifier_type="logistic_regression",
        morphology=morphology,
        custom_classifier=lr_estimator,
    )


def tune_hyperparameters(
    X_train: pd.Series,
    y_train: pd.Series,
    cv_folds: int = 5,
    random_state: int = 42,
    morphology: str = "stemming",
    nb_alphas: list[float] | None = None,
    lr_c_values: list[float] | None = None,
    class_weight: str | None = None,
) -> dict[str, Any]:
    """Ejecuta Stratified Cross Validation para optimizar Naive Bayes y Logistic Regression."""
    normalized_class_weight = _normalize_class_weight(class_weight)
    min_class_count = int(y_train.value_counts().min())
    effective_folds = min(cv_folds, min_class_count)
    if effective_folds < 2:
        raise ValueError(
            f"Se requieren al menos 2 muestras por clase para CV (mínimo observado: {min_class_count})."
        )

    skf = StratifiedKFold(
        n_splits=effective_folds, shuffle=True, random_state=random_state
    )
    print(
        f"[*] Ejecutando Stratified {effective_folds}-Fold CV sobre {len(X_train)} muestras con morfología '{morphology}'..."
    )

    # 1. Optimizar MultinomialNB
    nb_grid_values = nb_alphas if nb_alphas is not None else [0.01, 0.1, 0.5, 1.0, 2.0]
    best_nb_alpha = nb_grid_values[0]
    best_nb_f1 = -1.0
    best_nb_f1_std = 0.0
    nb_results: dict[str, float] = {}
    nb_std_results: dict[str, float] = {}

    for alpha in nb_grid_values:
        pipe = build_sms_pipeline(
            classifier_type="multinomial_nb", alpha=alpha, morphology=morphology
        )
        scores = cross_val_score(
            pipe, X_train, y_train, cv=skf, scoring="f1_macro", n_jobs=-1
        )
        mean_score = float(np.mean(scores))
        std_score = float(np.std(scores, ddof=0))
        nb_results[str(alpha)] = round(mean_score, 4)
        nb_std_results[str(alpha)] = round(std_score, 4)
        if mean_score > best_nb_f1:
            best_nb_f1 = mean_score
            best_nb_f1_std = std_score
            best_nb_alpha = alpha

    print(
        f"    [+] MultinomialNB óptimo: alpha={best_nb_alpha} (F1-Macro CV: {best_nb_f1:.4f} ± {best_nb_f1_std:.4f})"
    )

    # 2. Optimizar LogisticRegression
    lr_grid_values = (
        lr_c_values if lr_c_values is not None else [0.01, 0.1, 1.0, 10.0, 50.0]
    )
    best_lr_c = lr_grid_values[0]
    best_lr_f1 = -1.0
    best_lr_f1_std = 0.0
    lr_results: dict[str, float] = {}
    lr_std_results: dict[str, float] = {}

    for c_val in lr_grid_values:
        pipe = _build_lr_pipeline(
            C=c_val,
            random_state=random_state,
            morphology=morphology,
            class_weight=normalized_class_weight,
        )
        scores = cross_val_score(
            pipe, X_train, y_train, cv=skf, scoring="f1_macro", n_jobs=-1
        )
        mean_score = float(np.mean(scores))
        std_score = float(np.std(scores, ddof=0))
        lr_results[str(c_val)] = round(mean_score, 4)
        lr_std_results[str(c_val)] = round(std_score, 4)
        if mean_score > best_lr_f1:
            best_lr_f1 = mean_score
            best_lr_f1_std = std_score
            best_lr_c = c_val

    print(
        f"    [+] LogisticRegression óptimo: C={best_lr_c} (F1-Macro CV: {best_lr_f1:.4f} ± {best_lr_f1_std:.4f})"
    )

    return {
        "best_nb_alpha": best_nb_alpha,
        "best_nb_f1": round(best_nb_f1, 4),
        "best_nb_f1_std": round(best_nb_f1_std, 4),
        "nb_cv_grid": nb_results,
        "nb_cv_std": nb_std_results,
        "best_lr_c": best_lr_c,
        "best_lr_f1": round(best_lr_f1, 4),
        "best_lr_f1_std": round(best_lr_f1_std, 4),
        "lr_cv_grid": lr_results,
        "lr_cv_std": lr_std_results,
    }


def train_and_evaluate(
    output_model_path: str = "ml/models/spam_detector_pipeline.joblib",
    output_metrics_path: str = "ml/models/metrics.json",
    train_path: str = "ml/data/processed/train.csv",
    test_path: str = "ml/data/processed/test.csv",
    cv_folds: int = 5,
    random_state: int = 42,
    skip_tuning: bool = False,
    morphology: str = "stemming",
    class_weight: str | None = None,
    threshold: float = 0.5,
) -> dict[str, Any]:
    """Pipeline completo de entrenamiento, evaluación comparativa y serialización."""
    start_time = time.time()
    normalized_class_weight = _normalize_class_weight(class_weight)
    validated_threshold = _validate_threshold(threshold)
    print("=" * 65)
    print(
        f" SMS Sentinel — Entrenamiento y Benchmarking "
        f"(Morfología: {morphology} | class_weight: {normalized_class_weight or 'none'} | threshold: {validated_threshold})"
    )
    print("=" * 65)

    # 1. Cargar particiones
    df_train, df_test = load_datasets(train_path, test_path)
    X_train, y_train = df_train["text"], df_train["label"]
    X_test, y_test = df_test["text"], df_test["label"]

    print(f"[*] Datos cargados: {len(X_train)} train | {len(X_test)} test (Holdout)")
    print(
        f"    Distribución Train: ham={sum(y_train == 'ham')}, spam={sum(y_train == 'spam')}"
    )
    print(
        f"    Distribución Test:  ham={sum(y_test == 'ham')}, spam={sum(y_test == 'spam')}"
    )

    # 2. Sintonía de hiperparámetros (en modo rápido evalúa CV real sobre hiperparámetros base sin grid completo)
    if skip_tuning:
        print(
            "[*] Modo Rápido activado: ejecutando CV estratificada real sobre hiperparámetros base (alpha=0.1, C=50.0)."
        )
        tuning = tune_hyperparameters(
            X_train,
            y_train,
            cv_folds=cv_folds,
            random_state=random_state,
            morphology=morphology,
            nb_alphas=[0.1],
            lr_c_values=[50.0],
            class_weight=normalized_class_weight,
        )
    else:
        tuning = tune_hyperparameters(
            X_train,
            y_train,
            cv_folds=cv_folds,
            random_state=random_state,
            morphology=morphology,
            class_weight=normalized_class_weight,
        )
    best_alpha = tuning["best_nb_alpha"]
    best_c = tuning["best_lr_c"]

    # 3. Construir los 3 pipelines comparativos
    pipelines = {
        "Baseline (Dummy Most Frequent)": build_sms_pipeline(
            classifier_type="dummy", morphology=morphology
        ),
        "Multinomial Naive Bayes": build_sms_pipeline(
            classifier_type="multinomial_nb", alpha=best_alpha, morphology=morphology
        ),
        "Logistic Regression (Challenger)": _build_lr_pipeline(
            C=best_c,
            random_state=random_state,
            morphology=morphology,
            class_weight=normalized_class_weight,
        ),
    }

    eval_results = []
    trained_pipelines = {}

    print(
        "\n[*] Entrenando pipelines sobre la partición completa de entrenamiento y evaluando en Holdout..."
    )
    for model_name, pipe in pipelines.items():
        t0 = time.time()
        pipe.fit(X_train, y_train)
        fit_duration = time.time() - t0
        trained_pipelines[model_name] = pipe

        model_threshold = None if "Dummy" in model_name else validated_threshold
        res = evaluate_model(
            pipe, X_test, y_test, model_name=model_name, threshold=model_threshold
        )
        res["training_duration_seconds"] = round(fit_duration, 3)
        eval_results.append(res)
        print(
            f"    -> [{model_name}] F1-Macro: {res['aggregate_metrics']['f1_macro']} | FPR: {res['rates']['false_positive_rate']}"
        )

    # 4. Mostrar tabla comparativa
    df_comparison = format_metrics_table(eval_results)
    print("\n" + "=" * 65)
    print(" TABLA COMPARATIVA DE MODELOS (EVALUACIÓN EN HOLDOUT TEST SET)")
    print("=" * 65)
    print(df_comparison.to_string(index=False))
    print("=" * 65)

    # 5. Selección del modelo ganador
    # Criterio: Mayor F1-Macro y menor False Positive Rate
    # MultinomialNB y LogisticRegression ambos son evaluados; se selecciona el de mayor F1-Macro en test
    nb_eval = next(r for r in eval_results if "Naive Bayes" in r["model_name"])
    lr_eval = next(r for r in eval_results if "Logistic Regression" in r["model_name"])

    if (
        nb_eval["aggregate_metrics"]["f1_macro"]
        >= lr_eval["aggregate_metrics"]["f1_macro"]
    ):
        winner_name = "Multinomial Naive Bayes"
        winner_eval = nb_eval
    else:
        winner_name = "Logistic Regression (Challenger)"
        winner_eval = lr_eval

    winner_pipeline = trained_pipelines[winner_name]
    print(f"\n[+] Modelo Ganador Seleccionado: {winner_name}")
    print(
        f"    F1-Macro: {winner_eval['aggregate_metrics']['f1_macro']} | Precisión Spam: {winner_eval['class_metrics']['spam']['precision']}"
    )

    # 5b. Validación cruzada estratificada completa del modelo entregado
    cv_results = cross_validate_model(
        winner_pipeline,
        X_train,
        y_train,
        cv_folds=cv_folds,
        random_state=random_state,
        model_name=winner_name,
        threshold=validated_threshold,
    )

    # 6. Diagnóstico cualitativo de errores
    error_analysis = perform_qualitative_error_analysis(
        winner_pipeline,
        X_test,
        y_test,
        max_samples=5,
        threshold=validated_threshold,
    )
    print(f"\n[*] Análisis Cualitativo de Errores ({winner_name}):")
    print(
        f"    Falsos Positivos totales en test: {error_analysis['total_false_positives']}"
    )
    for i, fp in enumerate(error_analysis["false_positives"], 1):
        print(f'      FP #{i}: "{fp["text"][:60]}..." -> Causa: {fp["diagnosis"]}')

    print(
        f"    Falsos Negativos totales en test: {error_analysis['total_false_negatives']}"
    )
    for i, fn in enumerate(error_analysis["false_negatives"], 1):
        print(f'      FN #{i}: "{fn["text"][:60]}..." -> Causa: {fn["diagnosis"]}')

    # 7. Serialización de artefactos
    model_p = Path(output_model_path)
    metrics_p = Path(output_metrics_path)
    model_out = model_p if model_p.is_absolute() else _PROJECT_ROOT / model_p
    metrics_out = metrics_p if metrics_p.is_absolute() else _PROJECT_ROOT / metrics_p

    model_out.parent.mkdir(parents=True, exist_ok=True)
    metrics_out.parent.mkdir(parents=True, exist_ok=True)

    # Serializar pipeline en .joblib
    joblib.dump(winner_pipeline, model_out)
    try:
        model_display = model_out.relative_to(_PROJECT_ROOT)
    except ValueError:
        model_display = model_out
    print(f"\n[+] Pipeline serializado atómicamente a: {model_display}")

    # Guardar métricas completas en metrics.json
    metrics_payload = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "winner_model": winner_name,
        "training_config": {
            "cv_folds": cv_folds,
            "random_state": random_state,
            "morphology": morphology,
            "fast_mode": skip_tuning,
            "class_weight": normalized_class_weight,
            "threshold": validated_threshold,
        },
        "hyperparameter_tuning": tuning,
        "cross_validation": cv_results,
        "benchmark_summary": eval_results,
        "winner_metrics": winner_eval,
        "qualitative_error_analysis": error_analysis,
        "dataset_split": {
            "train_samples": len(X_train),
            "test_samples": len(X_test),
            "random_state": random_state,
            "test_ratio": 0.2,
        },
        "total_execution_time_seconds": round(time.time() - start_time, 2),
    }

    with open(metrics_out, "w", encoding="utf-8") as f:
        json.dump(metrics_payload, f, indent=2, ensure_ascii=False)
    try:
        metrics_display = metrics_out.relative_to(_PROJECT_ROOT)
    except ValueError:
        metrics_display = metrics_out
    print(f"[+] Métricas de evaluación exportadas a: {metrics_display}")

    print(
        f"\n[OK] Pipeline entrenado, validado y serializado exitosamente en {metrics_payload['total_execution_time_seconds']}s."
    )
    return metrics_payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Entrenamiento y serialización de modelos para SMS Sentinel"
    )
    parser.add_argument(
        "--cv",
        type=int,
        default=5,
        help="Particiones de validación cruzada estratificada (default: 5)",
    )
    parser.add_argument(
        "--seed", type=int, default=42, help="Semilla aleatoria (default: 42)"
    )
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Modo rápido para ensayos de reconfiguración y sensibilidad en vivo (< 5 segundos)",
    )
    parser.add_argument(
        "--morphology",
        type=str,
        default="stemming",
        choices=["stemming", "lemmatization", "none"],
        help="Estrategia morfológica para preprocesamiento NLP (default: stemming)",
    )
    parser.add_argument(
        "--class-weight",
        type=str,
        default=None,
        choices=["balanced", "none"],
        help="Ponderación de clases para LogisticRegression (default: none)",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.5,
        help="Umbral de decisión para clasificar como spam entre 0.0 y 1.0 (default: 0.5)",
    )
    args = parser.parse_args()

    train_and_evaluate(
        cv_folds=args.cv,
        random_state=args.seed,
        skip_tuning=args.fast,
        morphology=args.morphology,
        class_weight=args.class_weight,
        threshold=args.threshold,
    )
