"""Pruebas de equivalencia de la ruta rapida de puntuacion frente a scikit-learn (latencia de inferencia)."""

import csv
from pathlib import Path

import numpy as np
import pytest

from api.services.fast_scorer import build_fast_scorer
from api.services.inference import _predict_label_and_probabilities, load_ml_pipeline
from pipeline.nlp.pipeline_builder import build_sms_pipeline

ROOT = Path(__file__).resolve().parent.parent
TEST_CSV = ROOT / "ml" / "data" / "processed" / "test.csv"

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
_EDGE_TEXTS = [
    "",
    "zzzz qqqq xxxx",  # ninguna palabra pertenece al vocabulario
    "premio premio premio premio gratis gratis",  # frecuencias repetidas (sublinear tf)
    "Visita https://ejemplo.com o llama al 900123456 y confirma codigo 12345",
    "Nos vemos manana en la universidad",
]


def _assert_scorer_matches_pipeline(pipe, text: str) -> None:
    scorer = build_fast_scorer(pipe)
    assert scorer is not None
    label, probabilities, classes = scorer.score(text)

    assert label == pipe.predict([text])[0]
    assert classes == list(pipe.classes_)
    np.testing.assert_allclose(
        probabilities, pipe.predict_proba([text])[0], rtol=0, atol=1e-9
    )


@pytest.mark.parametrize("text", _EDGE_TEXTS)
def test_fast_scorer_matches_sklearn_on_edge_cases(text: str):
    pipe = build_sms_pipeline(classifier_type="logistic_regression")
    pipe.fit(_TRAIN_TEXTS, _TRAIN_LABELS)

    _assert_scorer_matches_pipeline(pipe, text)


def test_fast_scorer_matches_sklearn_on_real_model_and_dataset():
    real_pipeline, _ = load_ml_pipeline()
    if real_pipeline is None or not TEST_CSV.exists():
        pytest.skip("Artefactos del modelo o dataset de prueba no disponibles")

    with TEST_CSV.open(encoding="utf-8", newline="") as handle:
        messages = [row["text"] for row in csv.DictReader(handle)][:400]

    scorer = build_fast_scorer(real_pipeline)
    assert scorer is not None
    for text in messages:
        label, probabilities, _ = scorer.score(text)
        assert label == real_pipeline.predict([text])[0]
        np.testing.assert_allclose(
            probabilities, real_pipeline.predict_proba([text])[0], rtol=0, atol=1e-9
        )


def test_cached_scorer_is_rebuilt_when_pipeline_is_refitted():
    pipe = build_sms_pipeline(classifier_type="logistic_regression")
    pipe.fit(_TRAIN_TEXTS, _TRAIN_LABELS)
    text = "Reclama tu premio gratis ahora"
    _predict_label_and_probabilities(pipe, text)  # llena la cache con el primer ajuste

    pipe.fit(
        _TRAIN_TEXTS, ["ham"] * 4 + ["spam"] * 4
    )  # etiquetas invertidas: cambian los coeficientes
    label, probabilities, _ = _predict_label_and_probabilities(pipe, text)

    assert label == pipe.predict([text])[0]
    np.testing.assert_allclose(
        probabilities, pipe.predict_proba([text])[0], rtol=0, atol=1e-9
    )


def test_build_fast_scorer_returns_none_for_unsupported_pipelines():
    naive_bayes = build_sms_pipeline(classifier_type="multinomial_nb")
    naive_bayes.fit(_TRAIN_TEXTS, _TRAIN_LABELS)

    class _Stub:
        classes_ = np.array(["ham", "spam"])

    assert build_fast_scorer(naive_bayes) is None
    assert build_fast_scorer(_Stub()) is None
