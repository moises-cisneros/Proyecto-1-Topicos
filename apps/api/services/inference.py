"""Servicio de inferencia, carga de artefactos ML y cálculo de riesgo."""

import json
import logging
import re
import sys
import time
from pathlib import Path
from typing import Any, Optional

import joblib
from sklearn.pipeline import Pipeline

from api.config import DEFAULT_METRICS_PATH, DEFAULT_MODEL_PATH, resolve_path
from api.schemas import PredictionResponse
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


def load_ml_pipeline(model_path: Optional[Path] = None) -> tuple[Optional[Pipeline], str]:
    """Carga el pipeline entrenado desde disco y retorna (pipeline, model_name)."""
    register_legacy_pipeline_aliases()
    model_file = resolve_path(model_path or DEFAULT_MODEL_PATH)

    if not model_file.exists():
        logger.warning("Archivo de pipeline no encontrado en %s", model_file)
        return None, "ModelNotFound"

    try:
        loaded_pipeline = joblib.load(model_file)
        classifier = loaded_pipeline.named_steps.get("classifier")
        model_name = classifier.__class__.__name__ if classifier else "UnknownClassifier"
        logger.info("Pipeline ML cargado exitosamente desde %s (Modelo: %s)", model_file, model_name)
        return loaded_pipeline, model_name
    except Exception as exc:
        logger.error("Error al cargar pipeline ML desde %s: %s", model_file, exc, exc_info=True)
        return None, "ErrorLoadingModel"


def load_metrics_file(metrics_path: Optional[Path] = None) -> Optional[dict[str, Any]]:
    """Carga las métricas de evaluación del modelo desde disco."""
    metrics_file = resolve_path(metrics_path or DEFAULT_METRICS_PATH)
    if not metrics_file.exists():
        return None

    try:
        with open(metrics_file, "r", encoding="utf-8") as f:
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


def run_single_inference(pipeline: Pipeline, text: str) -> PredictionResponse:
    """Ejecuta la inferencia sobre una cadena de texto y retorna PredictionResponse."""
    t0 = time.perf_counter()

    prediction = pipeline.predict([text])[0]
    probabilities = pipeline.predict_proba([text])[0]
    classes = list(pipeline.classes_)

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
