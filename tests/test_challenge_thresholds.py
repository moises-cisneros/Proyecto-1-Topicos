"""Pruebas de umbrales mínimos en challenge_dev y control de falsos positivos en test (HU-30)."""

import json
from pathlib import Path

from ml.scripts.evaluate_challenge import evaluate_challenge

ROOT = Path(__file__).resolve().parent.parent
METRICS_PATH = ROOT / "ml/models/metrics.json"
MODEL_PATH = ROOT / "ml/models/spam_detector_pipeline.joblib"

# Línea base documentada antes de HU-30:
# - challenge_dev spam_recall = 0.2500
# - test FPR (Logistic Regression) = 0.00518
BASELINE_CHALLENGE_DEV_RECALL = 0.25
BASELINE_TEST_FPR = 0.00518
MAX_FPR_INCREASE = 0.01


def test_challenge_dev_meets_minimum_recall():
    """El modelo publicado debe mejorar sustancialmente el recall de spam en challenge_dev."""
    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    configured_threshold = float(metrics["training_config"]["threshold"])

    result = evaluate_challenge(
        model_path=MODEL_PATH,
        splits=["dev"],
        threshold=configured_threshold,
    )
    dev_metrics = result["splits"]["challenge_dev"]

    assert dev_metrics["spam_recall"] > BASELINE_CHALLENGE_DEV_RECALL
    assert dev_metrics["spam_recall"] >= 0.90


def test_holdout_test_fpr_within_tolerance():
    """La tasa de falsos positivos en test no debe subir más de 1 punto porcentual frente a la línea base."""
    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    winner_fpr = float(metrics["winner_metrics"]["rates"]["false_positive_rate"])
    spam_precision = float(
        metrics["winner_metrics"]["class_metrics"]["spam"]["precision"]
    )

    assert winner_fpr <= BASELINE_TEST_FPR + MAX_FPR_INCREASE
    assert spam_precision >= 0.94
