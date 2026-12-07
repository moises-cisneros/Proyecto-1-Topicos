"""Pruebas de consistencia documental entre docs/ y ml/models/metrics.json (HU-17)."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
METRICS_PATH = ROOT / "ml" / "models" / "metrics.json"
INFORME_PATH = ROOT / "docs" / "informe_tecnico.md"
PRESENTACION_GENERATOR_PATH = ROOT / "scripts" / "generate_presentation.py"


def _load_metrics() -> dict:
    return json.loads(METRICS_PATH.read_text(encoding="utf-8"))


def _format_thousands_dot(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def test_informe_metrics_match_metrics_json():
    """Verifica que todas las métricas del informe técnico coincidan con ml/models/metrics.json."""
    metrics = _load_metrics()
    informe = INFORME_PATH.read_text(encoding="utf-8")

    winner = metrics["winner_metrics"]
    agg = winner["aggregate_metrics"]
    cls_spam = winner["class_metrics"]["spam"]
    cm = winner["confusion_matrix"]
    rates = winner["rates"]

    expected_tokens = [
        f"{agg['accuracy'] * 100:.2f}%",
        f"{agg['f1_macro']:.4f}",
        f"{cls_spam['precision'] * 100:.2f}%",
        f"{cls_spam['recall'] * 100:.2f}%",
        f"{cls_spam['f1_score']:.4f}",
        f"{rates['false_positive_rate'] * 100:.2f}%",
        f"{rates['false_negative_rate'] * 100:.2f}%",
        f"**Verdaderos Negativos (TN):** {cm['tn']}",
        f"**Falsos Positivos (FP):** {cm['fp']}",
        f"**Falsos Negativos (FN):** {cm['fn']}",
        f"**Verdaderos Positivos (TP):** {cm['tp']}",
        _format_thousands_dot(metrics["dataset_split"]["test_samples"]),
        _format_thousands_dot(metrics["dataset_split"]["train_samples"]),
    ]

    for token in expected_tokens:
        assert token in informe, (
            f"Falta '{token}' de metrics.json en docs/informe_tecnico.md"
        )

    # Verificar también Baseline y Multinomial NB en la tabla comparativa
    by_name = {entry["model_name"]: entry for entry in metrics["benchmark_summary"]}
    nb = by_name["Multinomial Naive Bayes"]
    baseline = by_name["Baseline (Dummy Most Frequent)"]

    for token in [
        f"{baseline['aggregate_metrics']['accuracy'] * 100:.2f}%",
        f"{baseline['aggregate_metrics']['f1_macro']:.4f}",
        f"{nb['aggregate_metrics']['accuracy'] * 100:.2f}%",
        f"{nb['aggregate_metrics']['f1_macro']:.4f}",
        f"{nb['class_metrics']['spam']['precision'] * 100:.2f}%",
        f"{nb['class_metrics']['spam']['recall'] * 100:.2f}%",
        f"{nb['class_metrics']['spam']['f1_score']:.4f}",
    ]:
        assert token in informe, (
            f"Falta '{token}' de benchmark_summary en docs/informe_tecnico.md"
        )


def test_presentacion_metrics_match_metrics_json():
    """Verifica que las cifras del generador de los .pptx claro y oscuro coincidan con ml/models/metrics.json."""
    metrics = _load_metrics()
    presentacion = PRESENTACION_GENERATOR_PATH.read_text(encoding="utf-8")

    winner = metrics["winner_metrics"]
    agg = winner["aggregate_metrics"]
    cls_spam = winner["class_metrics"]["spam"]
    rates = winner["rates"]

    expected_tokens = [
        f"{agg['accuracy'] * 100:.2f}%",
        f"{agg['f1_macro']:.4f}",
        f"{cls_spam['precision'] * 100:.2f}%",
        f"{cls_spam['recall'] * 100:.2f}%",
        f"{cls_spam['f1_score']:.4f}",
        f"{rates['false_positive_rate'] * 100:.2f}%",
        f"{rates['false_negative_rate'] * 100:.2f}%",
        _format_thousands_dot(metrics["dataset_split"]["test_samples"]),
    ]

    for token in expected_tokens:
        assert token in presentacion, (
            f"Falta '{token}' de metrics.json en scripts/generate_presentation.py"
        )


def test_informe_does_not_claim_no_duplicates():
    """Verifica que el informe técnico no afirme ausencia de duplicados en el corpus crudo."""
    informe = INFORME_PATH.read_text(encoding="utf-8")
    lowered = informe.lower()

    assert "sin valores nulos ni duplicados residuales" not in lowered
    assert not re.search(r"5\.572[^.\n]*sin\s+duplicados", lowered)
    assert "deduplicación" in lowered
    assert "5.101" in informe
    assert "batch_samples.csv" in informe
