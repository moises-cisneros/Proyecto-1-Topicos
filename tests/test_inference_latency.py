"""Validacion del rango de latencia de inferencia: mejor caso < 2 ms, peor caso de referencia ~5 ms.

La latencia se mide con el artefacto versionado y mensajes reales del conjunto de prueba, sin red ni base de datos.
"""

import csv
import gc
import os
import statistics
from pathlib import Path

import pytest

from api.services.inference import load_ml_pipeline, run_single_inference

ROOT = Path(__file__).resolve().parent.parent
TEST_CSV = ROOT / "ml" / "data" / "processed" / "test.csv"

# Estos tests miden tiempo real, por lo que dependen de la maquina. En un equipo lento o con carga
# se puede ampliar el margen sin editar el codigo: LATENCY_SLACK=2 duplica ambos umbrales.
# El valor por defecto (1.0) mantiene los umbrales del requisito.
LATENCY_SLACK = float(os.getenv("LATENCY_SLACK", "1.0"))
BEST_CASE_MS = 2.0 * LATENCY_SLACK
WORST_CASE_REFERENCE_MS = 5.0 * LATENCY_SLACK


@pytest.fixture(scope="module")
def real_pipeline():
    pipe, _ = load_ml_pipeline()
    if pipe is None or not TEST_CSV.exists():
        pytest.skip("Artefactos del modelo o dataset de prueba no disponibles")
    return pipe


@pytest.fixture(scope="module")
def messages() -> list[str]:
    with TEST_CSV.open(encoding="utf-8", newline="") as handle:
        return [row["text"] for row in csv.DictReader(handle) if row["text"]][:600]


ROUNDS = 3  # mejor de N rondas: la carga puntual de CPU afecta a una ronda, una regresion real a todas


@pytest.fixture(autouse=True)
def _gc_paused_during_measurement():
    """Como `timeit`: sin recoleccion de basura durante la medicion.

    En la suite completa el heap lo llenan tests anteriores (entrenamientos); una pausa del GC
    se contaria como latencia de inferencia y falsearia el p99.
    """
    gc.collect()
    gc.disable()
    try:
        yield
    finally:
        gc.enable()


def _latencies(pipe, texts: list[str]) -> list[float]:
    for text in texts[:30]:  # calentamiento (cache de stemming, imports perezosos)
        run_single_inference(pipe, text)
    return [run_single_inference(pipe, text).latency_ms for text in texts]


def _p99(latencies: list[float]) -> float:
    ordered = sorted(latencies)
    return ordered[int(0.99 * (len(ordered) - 1))]


def test_best_case_median_latency_is_under_two_milliseconds(real_pipeline, messages):
    best_median = min(
        statistics.median(_latencies(real_pipeline, messages)) for _ in range(ROUNDS)
    )

    assert best_median < BEST_CASE_MS


def test_worst_case_p99_latency_stays_within_reference_range(real_pipeline, messages):
    best_p99 = min(_p99(_latencies(real_pipeline, messages)) for _ in range(ROUNDS))

    assert best_p99 < WORST_CASE_REFERENCE_MS


def test_very_long_message_stays_within_worst_case_reference(real_pipeline, messages):
    long_text = " ".join(messages[:12])[:1500]
    for _ in range(5):
        run_single_inference(real_pipeline, long_text)

    best_median = min(
        statistics.median(
            [
                run_single_inference(real_pipeline, long_text).latency_ms
                for _ in range(50)
            ]
        )
        for _ in range(ROUNDS)
    )

    assert best_median < WORST_CASE_REFERENCE_MS
