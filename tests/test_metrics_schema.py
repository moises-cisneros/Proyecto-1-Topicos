"""Pruebas unitarias del esquema de metrics.json y validación cruzada real."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from pipeline.models import train as train_module
from pipeline.models.train import train_and_evaluate

EXPECTED_CV_METRICS = {
    "accuracy",
    "f1_macro",
    "f1_weighted",
    "ham_precision",
    "ham_recall",
    "ham_f1",
    "spam_precision",
    "spam_recall",
    "spam_f1",
    "false_positive_rate",
}


def _write_small_dataset(tmp_path: Path) -> tuple[Path, Path]:
    """Crea un conjunto pequeño estratificado para pruebas de entrenamiento en tmp_path."""
    train_rows = []
    for idx in range(10):
        train_rows.append(
            {
                "text": f"URGENTE gana premio {idx}000 euros entra a http://promo{idx}.com o llama al 90010020{idx}",
                "label": "spam",
            }
        )
        train_rows.append(
            {
                "text": f"Hola amigo nos vemos a las {idx + 1} en la universidad para estudiar",
                "label": "ham",
            }
        )

    test_rows = [
        {
            "text": "PREMIO exclusivo reclama 500 euros en http://ganar-ya.es",
            "label": "spam",
        },
        {"text": "URGENTE cuenta bloqueada llame al 900888777 ahora", "label": "spam"},
        {"text": "Buenas tardes, te envio el resumen de la clase", "label": "ham"},
        {"text": "Mama llego a cenar a las ocho a casa", "label": "ham"},
    ]

    train_csv = tmp_path / "train.csv"
    test_csv = tmp_path / "test.csv"
    pd.DataFrame(train_rows).to_csv(train_csv, index=False)
    pd.DataFrame(test_rows).to_csv(test_csv, index=False)
    return train_csv, test_csv


def test_metrics_json_schema_has_real_cv_mean_and_std(tmp_path: Path):
    """Valida que metrics.json incluye CV real con media y desviación por métrica y sin valores fijos."""
    train_csv, test_csv = _write_small_dataset(tmp_path)
    model_out = tmp_path / "model.joblib"
    metrics_out = tmp_path / "metrics.json"

    train_and_evaluate(
        output_model_path=str(model_out),
        output_metrics_path=str(metrics_out),
        train_path=str(train_csv),
        test_path=str(test_csv),
        cv_folds=5,
        random_state=42,
        skip_tuning=True,
    )

    data = json.loads(metrics_out.read_text(encoding="utf-8"))

    for key in (
        "timestamp",
        "winner_model",
        "training_config",
        "hyperparameter_tuning",
        "cross_validation",
        "benchmark_summary",
        "winner_metrics",
        "qualitative_error_analysis",
        "dataset_split",
    ):
        assert key in data, f"Falta la clave obligatoria '{key}' en metrics.json"

    tuning = data["hyperparameter_tuning"]
    assert "fast_mode" not in tuning["nb_cv_grid"]
    assert "fast_mode" not in tuning["lr_cv_grid"]
    assert all(isinstance(v, (int, float)) for v in tuning["nb_cv_grid"].values())
    assert all(isinstance(v, (int, float)) for v in tuning["lr_cv_grid"].values())
    assert "nb_cv_std" in tuning
    assert "lr_cv_std" in tuning
    assert "best_nb_f1_std" in tuning
    assert "best_lr_f1_std" in tuning

    cv = data["cross_validation"]
    assert cv["cv_folds"] == 5
    assert cv["random_state"] == 42
    assert cv["model_name"] == data["winner_model"]

    cv_metrics = cv["metrics"]
    assert EXPECTED_CV_METRICS.issubset(cv_metrics.keys())
    for metric_name in EXPECTED_CV_METRICS:
        entry = cv_metrics[metric_name]
        assert isinstance(entry["mean"], float)
        assert isinstance(entry["std"], float)
        assert 0.0 <= entry["mean"] <= 1.0
        assert entry["std"] >= 0.0


def test_train_source_has_no_hardcoded_cv_metrics():
    """Garantiza que train.py no contiene los valores fijos históricos de modo rápido."""
    source = Path(train_module.__file__).read_text(encoding="utf-8")
    assert "0.9614" not in source
    assert "0.9634" not in source
    assert '{"fast_mode": True}' not in source
