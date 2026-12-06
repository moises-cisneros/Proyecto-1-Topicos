"""Pruebas unitarias para el servicio de inferencia y configuración de la API."""

from pathlib import Path

import numpy as np
import pytest

from api.config import resolve_path
from api.schemas import PredictionResponse
from api.services.inference import (
    compute_risk_level,
    extract_detected_tokens,
    load_metrics_file,
    load_ml_pipeline,
    run_single_inference,
)


class _StubPipeline:
    """Dobles de prueba deterministas para sklearn.pipeline.Pipeline."""

    def __init__(self, label: str, prob_ham: float, prob_spam: float) -> None:
        self._label = label
        self._probs = np.array([[prob_ham, prob_spam]])
        self.classes_ = np.array(["ham", "spam"])

    def predict(self, texts: list[str]) -> np.ndarray:
        return np.array([self._label for _ in texts])

    def predict_proba(self, texts: list[str]) -> np.ndarray:
        return self._probs


@pytest.mark.parametrize(
    "probability,expected",
    [
        (0.0, "BAJO"),
        (0.3499, "BAJO"),
        (0.35, "MEDIO"),
        (0.50, "MEDIO"),
        (0.6999, "MEDIO"),
        (0.70, "CRÍTICO"),
        (0.99, "CRÍTICO"),
        (1.0, "CRÍTICO"),
    ],
)
def test_compute_risk_level_boundaries(probability: float, expected: str):
    """Verifica los umbrales exactos 0.35 (MEDIO) y 0.70 (CRÍTICO)."""
    assert compute_risk_level(probability) == expected


def test_extract_detected_tokens_entities_and_deduplication():
    """Extrae tokens sintéticos únicos preservando el orden de aparición."""
    text = (
        "Visita https://ejemplo.com o http://otro.es, llama al 900123456 "
        "y confirma código 12345."
    )
    tokens = extract_detected_tokens(text)
    assert "TOKEN_URL" in tokens
    assert "TOKEN_TEL" in tokens
    assert "TOKEN_NUM" in tokens
    assert len(tokens) == len(set(tokens))


def test_extract_detected_tokens_plain_text():
    """Un mensaje sin entidades sintéticas retorna lista vacía."""
    assert extract_detected_tokens("Hola amigo nos vemos mañana") == []


def test_run_single_inference_spam_and_ham():
    """Verifica etiqueta, redondeo de probabilidades, riesgo, tokens y latencia."""
    spam_pipeline = _StubPipeline("spam", prob_ham=0.12344, prob_spam=0.87656)
    spam_text = "URGENTE entra a https://banco.es ya"
    res_spam = run_single_inference(spam_pipeline, spam_text)

    assert isinstance(res_spam, PredictionResponse)
    assert res_spam.label == "spam"
    assert res_spam.spam_probability == 0.8766
    assert res_spam.ham_probability == 0.1234
    assert res_spam.risk_level == "CRÍTICO"
    assert "TOKEN_URL" in res_spam.detected_tokens
    assert res_spam.latency_ms >= 0.0
    assert res_spam.text == spam_text

    ham_pipeline = _StubPipeline("ham", prob_ham=0.91, prob_spam=0.09)
    res_ham = run_single_inference(ham_pipeline, "Nos vemos en clase")
    assert res_ham.label == "ham"
    assert res_ham.risk_level == "BAJO"
    assert res_ham.detected_tokens == []


def test_load_artifacts_missing_paths(tmp_path: Path):
    """Rutas inexistentes degradan con seguridad sin lanzar excepciones."""
    pipeline, model_name = load_ml_pipeline(tmp_path / "missing.joblib")
    assert pipeline is None
    assert model_name == "ModelNotFound"

    metrics = load_metrics_file(tmp_path / "missing_metrics.json")
    assert metrics is None


def test_resolve_path_existing_file(tmp_path: Path):
    """resolve_path retorna la ruta absoluta cuando el archivo existe."""
    sample = tmp_path / "dummy.txt"
    sample.write_text("ok", encoding="utf-8")
    resolved = resolve_path(sample)
    assert resolved == sample
