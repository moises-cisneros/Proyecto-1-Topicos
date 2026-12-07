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
        (0.3999, "BAJO"),
        (0.40, "MEDIO"),
        (0.50, "MEDIO"),
        (0.7499, "MEDIO"),
        (0.75, "CRÍTICO"),
        (0.99, "CRÍTICO"),
        (1.0, "CRÍTICO"),
    ],
)
def test_compute_risk_level_boundaries(probability: float, expected: str):
    """Verifica los umbrales exactos 0.40 (MEDIO) y 0.75 (CRÍTICO)."""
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


_TRAIN_TEXTS = [
    "URGENTE gana premio entra a http://promo.com ya",
    "Tu cuenta bancaria fue bloqueada verifica en http://banco-falso.com",
    "Reclama tu premio de 5000 euros llama al 900123456",
    "Oferta exclusiva gratis haz clic aqui ahora",
    "Hola mama llego tarde a cenar",
    "Nos vemos en clase manana a las ocho",
    "Recordatorio de tu cita medica el martes",
    "Gracias por la ayuda con la tarea",
]
_TRAIN_LABELS = ["spam"] * 4 + ["ham"] * 4
_SAMPLE_MESSAGES = [
    "URGENTE tu cuenta fue bloqueada entra a http://banco-falso.com",
    "Nos vemos manana en la universidad",
    "Gana un premio gratis llama al 900123456",
]


def _fitted_real_pipeline():
    from pipeline.nlp.pipeline_builder import build_sms_pipeline

    pipe = build_sms_pipeline(classifier_type="logistic_regression")
    pipe.fit(_TRAIN_TEXTS, _TRAIN_LABELS)
    return pipe


@pytest.mark.parametrize("fast_path_enabled", [True, False])
def test_run_single_inference_never_vectorizes_text_more_than_once(
    monkeypatch, fast_path_enabled: bool
):
    """El TF-IDF es el paso mas caro: nunca debe ejecutarse mas de una vez por mensaje (latencia < 2 ms).

    Con la ruta rapida no se invoca `transform`; sin ella (ruta estandar de respaldo) se invoca exactamente una vez.
    """
    from api.services import inference

    pipe = _fitted_real_pipeline()
    if not fast_path_enabled:
        monkeypatch.setattr(inference, "_get_fast_scorer", lambda _pipeline: None)
    tfidf = pipe.named_steps["tfidf"]
    original_transform = tfidf.transform
    calls: list[int] = []

    def counting_transform(texts):
        calls.append(1)
        return original_transform(texts)

    monkeypatch.setattr(tfidf, "transform", counting_transform)

    run_single_inference(pipe, _SAMPLE_MESSAGES[0])

    assert len(calls) == (0 if fast_path_enabled else 1)


@pytest.mark.parametrize("text", _SAMPLE_MESSAGES)
def test_run_single_inference_matches_pipeline_outputs(text: str):
    """La ruta optimizada devuelve exactamente la misma etiqueta y probabilidades que Pipeline.predict/predict_proba."""
    pipe = _fitted_real_pipeline()
    expected_label = pipe.predict([text])[0]
    expected_proba = pipe.predict_proba([text])[0]
    classes = list(pipe.classes_)

    result = run_single_inference(pipe, text)

    assert result.label == expected_label
    assert result.spam_probability == round(
        float(expected_proba[classes.index("spam")]), 4
    )
    assert result.ham_probability == round(
        float(expected_proba[classes.index("ham")]), 4
    )


def test_real_model_inference_median_latency_is_under_two_milliseconds():
    """Objetivo de diseno del modelo: mediana de latencia de inferencia menor a 2 ms con el artefacto versionado."""
    import statistics

    real_pipeline, _ = load_ml_pipeline()
    if real_pipeline is None:
        pytest.skip("Artefacto joblib del modelo no disponible")

    run_single_inference(real_pipeline, _SAMPLE_MESSAGES[0])  # calentamiento
    # Mejor de 3 rondas: la carga puntual de CPU afecta a una ronda, una regresion real a todas.
    best_median = min(
        statistics.median(
            [
                run_single_inference(
                    real_pipeline, _SAMPLE_MESSAGES[i % len(_SAMPLE_MESSAGES)]
                ).latency_ms
                for i in range(200)
            ]
        )
        for _ in range(3)
    )

    assert best_median < 2.0
