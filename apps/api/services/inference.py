"""Servicio de inferencia, carga de artefactos ML y cálculo de riesgo."""

import json
import logging
import re
import sys
import time
import weakref
from pathlib import Path
from typing import Any

import joblib
from sklearn.pipeline import Pipeline

from api.config import DEFAULT_METRICS_PATH, DEFAULT_MODEL_PATH, resolve_path
from api.schemas import PredictionResponse
from api.services.fast_scorer import FastScorer, build_fast_scorer
from pipeline.nlp.normalizer import normalize_text

# Importar preprocess_for_pipeline para deserialización correcta de joblib
from pipeline.nlp.pipeline_builder import preprocess_for_pipeline  # noqa: F401

logger = logging.getLogger("sms_sentinel.api")


def register_legacy_pipeline_aliases() -> None:
    """Registra alias en sys.modules para artefactos serializados con namespace 'src'."""
    try:
        import pipeline
        import pipeline.models
        import pipeline.nlp

        sys.modules["src"] = pipeline
        sys.modules["src.nlp"] = pipeline.nlp
        sys.modules["src.models"] = pipeline.models
    except ImportError:
        pass


def load_ml_pipeline(model_path: Path | None = None) -> tuple[Pipeline | None, str]:
    """Carga el pipeline entrenado desde disco y retorna (pipeline, model_name)."""
    register_legacy_pipeline_aliases()
    model_file = resolve_path(model_path or DEFAULT_MODEL_PATH)

    if not model_file.exists():
        logger.warning("Archivo de pipeline no encontrado en %s", model_file)
        return None, "ModelNotFound"

    try:
        loaded_pipeline = joblib.load(model_file)
        classifier = loaded_pipeline.named_steps.get("classifier")
        model_name = (
            classifier.__class__.__name__ if classifier else "UnknownClassifier"
        )
        logger.info(
            "Pipeline ML cargado exitosamente desde %s (Modelo: %s)",
            model_file,
            model_name,
        )
        return loaded_pipeline, model_name
    except Exception as exc:
        logger.error(
            "Error al cargar pipeline ML desde %s: %s", model_file, exc, exc_info=True
        )
        return None, "ErrorLoadingModel"


def load_metrics_file(metrics_path: Path | None = None) -> dict[str, Any] | None:
    """Carga las métricas de evaluación del modelo desde disco."""
    metrics_file = resolve_path(metrics_path or DEFAULT_METRICS_PATH)
    if not metrics_file.exists():
        return None

    try:
        with open(metrics_file, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def compute_risk_level(spam_probability: float) -> str:
    """Calcula el nivel de riesgo semántico a partir de la probabilidad de spam.

    Umbrales calibrados sobre challenge_dev (HU-30):
    - CRÍTICO: >= 0.75
    - MEDIO:   >= 0.40
    - BAJO:    < 0.40
    """
    if spam_probability >= 0.75:
        return "CRÍTICO"
    if spam_probability >= 0.40:
        return "MEDIO"
    return "BAJO"


def extract_detected_tokens(raw_text: str) -> list[str]:
    """Extrae los tokens sintéticos detectados durante la normalización."""
    normalized = normalize_text(raw_text)
    return list(dict.fromkeys(re.findall(r"TOKEN_[A-Z]+", normalized)))


# Un FastScorer por objeto de pipeline cargado (None si su forma no es soportada). Cada entrada guarda
# los atributos ajustados con los que se construyo (vocabulario y coeficientes): si el pipeline se
# reajusta en el mismo objeto, scikit-learn asigna objetos nuevos y la entrada se reconstruye.
_FAST_SCORERS: "weakref.WeakKeyDictionary[Any, tuple[Any, Any, FastScorer | None]]" = (
    weakref.WeakKeyDictionary()
)


def _fitted_state(pipeline: Any) -> tuple[Any, Any]:
    """Devuelve los objetos ajustados que identifican el estado actual del pipeline."""
    steps = getattr(pipeline, "steps", None) or []
    vocabulary = getattr(steps[0][1], "vocabulary_", None) if steps else None
    coefficients = getattr(steps[-1][1], "coef_", None) if steps else None
    return vocabulary, coefficients


def _get_fast_scorer(pipeline: Any) -> FastScorer | None:
    vocabulary, coefficients = _fitted_state(pipeline)
    try:
        cached = _FAST_SCORERS.get(pipeline)
        if cached is not None and cached[0] is vocabulary and cached[1] is coefficients:
            return cached[2]
        scorer = build_fast_scorer(pipeline)
        _FAST_SCORERS[pipeline] = (vocabulary, coefficients, scorer)
        return scorer
    except TypeError:  # objeto sin soporte de weakref: se usa la ruta estandar
        return None


def _predict_label_and_probabilities(
    pipeline: Pipeline, text: str
) -> tuple[Any, Any, list[Any]]:
    """Retorna (etiqueta, probabilidades, clases) con el menor costo posible.

    Ruta 1 (FastScorer): puntuacion directa para TF-IDF + regresion logistica binaria.
    Ruta 2: vectoriza una sola vez con los pasos del pipeline y reutiliza la matriz.
    Ruta 3: pipeline sin `steps` (dobles de prueba): predict/predict_proba estandar.

    Pipeline.predict y Pipeline.predict_proba repiten el preprocesamiento y el TF-IDF, que
    es el paso mas caro (~0.5 ms). Se transforma una vez y se reutiliza la matriz para ambos
    resultados, manteniendo exactamente la misma salida que el pipeline completo.
    """
    scorer = _get_fast_scorer(pipeline)
    if scorer is not None:
        return scorer.score(text)

    steps = getattr(pipeline, "steps", None)
    if not steps:
        return (
            pipeline.predict([text])[0],
            pipeline.predict_proba([text])[0],
            list(pipeline.classes_),
        )

    features: Any = [text]
    for _, step in steps[:-1]:
        if step is not None and step != "passthrough":
            features = step.transform(features)
    classifier = steps[-1][1]
    return (
        classifier.predict(features)[0],
        classifier.predict_proba(features)[0],
        list(classifier.classes_),
    )


def run_single_inference(pipeline: Pipeline, text: str) -> PredictionResponse:
    """Ejecuta la inferencia sobre una cadena de texto y retorna PredictionResponse."""
    t0 = time.perf_counter()

    prediction, probabilities, classes = _predict_label_and_probabilities(
        pipeline, text
    )

    spam_idx = classes.index("spam")
    ham_idx = classes.index("ham")

    prob_spam = float(probabilities[spam_idx])
    prob_ham = float(probabilities[ham_idx])

    risk_level = compute_risk_level(prob_spam)
    detected_tokens = extract_detected_tokens(text)
    latency_ms = round((time.perf_counter() - t0) * 1000, 3)

    return PredictionResponse(
        label=str(prediction),
        spam_probability=round(prob_spam, 4),
        ham_probability=round(prob_ham, 4),
        risk_level=risk_level,
        latency_ms=latency_ms,
        detected_tokens=detected_tokens,
        text=text,
    )
