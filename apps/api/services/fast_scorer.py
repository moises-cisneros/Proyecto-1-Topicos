"""Ruta rapida de puntuacion para pipelines TF-IDF + regresion logistica binaria.

scikit-learn valida tipos y estado del modelo en cada llamada (check_array, check_is_fitted),
un costo mayor que el calculo en si para un solo mensaje. Este modulo replica unicamente la
parte matematica (conteo, TF-IDF sublineal, normalizacion L2 y regresion logistica) y reutiliza
el analizador exacto del vectorizador entrenado, por lo que las caracteristicas son identicas.

Solo se activa cuando el pipeline tiene exactamente esa forma; en cualquier otro caso
`build_fast_scorer` retorna None y el servicio usa la ruta estandar de scikit-learn.
"""

import math
from collections.abc import Callable
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression


class FastScorer:
    """Puntua un mensaje con los parametros ya entrenados, sin la validacion de scikit-learn."""

    def __init__(
        self,
        analyzer: Callable[[str], list[str]],
        vocabulary: dict[str, int],
        idf: list[float],
        coefficients: list[float],
        intercept: float,
        classes: list[Any],
        sublinear_tf: bool,
        l2_norm: bool,
    ) -> None:
        self._analyzer = analyzer
        self._vocabulary = vocabulary
        self._idf = idf
        self._coefficients = coefficients
        self._intercept = intercept
        self._classes = classes
        self._sublinear_tf = sublinear_tf
        self._l2_norm = l2_norm

    def score(self, text: str) -> tuple[Any, list[float], list[Any]]:
        """Retorna (etiqueta, probabilidades en el orden de clases, clases)."""
        counts: dict[int, int] = {}
        vocabulary = self._vocabulary
        for term in self._analyzer(text):
            index = vocabulary.get(term)
            if index is not None:
                counts[index] = counts.get(index, 0) + 1

        weights: dict[int, float] = {}
        squared_sum = 0.0
        for index, count in counts.items():
            tf = 1.0 + math.log(count) if self._sublinear_tf else float(count)
            weight = tf * self._idf[index]
            weights[index] = weight
            squared_sum += weight * weight

        norm = math.sqrt(squared_sum) if self._l2_norm else 1.0
        decision = self._intercept
        if norm > 0.0:
            coefficients = self._coefficients
            # Dividir el producto punto por la norma equivale a normalizar L2 el vector TF-IDF antes
            # de multiplicarlo por los coeficientes (como hace Pipeline.predict), pero evita
            # construir el vector normalizado: solo se recorren los terminos presentes en el mensaje.
            decision += (
                sum(weight * coefficients[index] for index, weight in weights.items())
                / norm
            )

        probability_positive = (
            1.0 / (1.0 + math.exp(-decision))
            if decision >= 0
            else _sigmoid_negative(decision)
        )
        probabilities = [1.0 - probability_positive, probability_positive]
        label = self._classes[1] if decision > 0 else self._classes[0]
        return label, probabilities, self._classes


def _sigmoid_negative(decision: float) -> float:
    exp_decision = math.exp(decision)
    return exp_decision / (1.0 + exp_decision)


def build_fast_scorer(pipeline: Any) -> FastScorer | None:
    """Construye un FastScorer si el pipeline es (TfidfVectorizer -> LogisticRegression binaria)."""
    steps = getattr(pipeline, "steps", None)
    if not steps or len(steps) != 2:
        return None

    vectorizer, classifier = steps[0][1], steps[1][1]
    if (
        type(vectorizer) is not TfidfVectorizer
        or type(classifier) is not LogisticRegression
    ):
        return None
    if vectorizer.binary or vectorizer.analyzer != "word" or not vectorizer.use_idf:
        return None
    if vectorizer.norm not in ("l2", None):
        return None
    if classifier.coef_.shape[0] != 1 or len(classifier.classes_) != 2:
        return None

    return FastScorer(
        analyzer=vectorizer.build_analyzer(),
        vocabulary=dict(vectorizer.vocabulary_),
        idf=vectorizer.idf_.tolist(),
        coefficients=classifier.coef_[0].tolist(),
        intercept=float(classifier.intercept_[0]),
        classes=list(classifier.classes_),
        sublinear_tf=bool(vectorizer.sublinear_tf),
        l2_norm=vectorizer.norm == "l2",
    )
