"""Pruebas unitarias y de integración para parámetros de entrenamiento (--class-weight, --threshold)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import joblib
import pandas as pd
import pytest

from pipeline.models.evaluate import evaluate_model
from pipeline.models.train import _build_lr_pipeline, train_and_evaluate
from pipeline.nlp.pipeline_builder import build_sms_pipeline

_PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _write_small_dataset(tmp_path: Path) -> tuple[Path, Path]:
    """Crea datasets estratificados pequeños para pruebas de opciones de entrenamiento."""
    train_rows = []
    for idx in range(10):
        train_rows.append(
            {
                "text": f"URGENTE premio {idx}000 euros http://sorteo{idx}.com llama al 90011122{idx}",
                "label": "spam",
            }
        )
        train_rows.append(
            {
                "text": f"Hola compañero nos vemos a las {idx + 1} en la biblioteca",
                "label": "ham",
            }
        )

    test_rows = [
        {"text": "GANADOR reclama 1000 euros en http://premio.es ya", "label": "spam"},
        {"text": "AVISO cuenta suspendida llame al 900222333", "label": "spam"},
        {"text": "Nos vemos mañana para almorzar juntos", "label": "ham"},
        {"text": "Recuerda traer el cuaderno de apuntes hoy", "label": "ham"},
    ]

    train_csv = tmp_path / "train.csv"
    test_csv = tmp_path / "test.csv"
    pd.DataFrame(train_rows).to_csv(train_csv, index=False)
    pd.DataFrame(test_rows).to_csv(test_csv, index=False)
    return train_csv, test_csv


def test_class_weight_reaches_logistic_regression_estimator():
    """Verifica que class_weight='balanced' llega al clasificador LogisticRegression."""
    pipe = _build_lr_pipeline(
        C=10.0, random_state=42, morphology="stemming", class_weight="balanced"
    )
    clf = pipe.named_steps["classifier"]
    assert clf.class_weight == "balanced"


def test_threshold_affects_evaluate_model_predictions():
    """Verifica que el parámetro threshold controla la decisión de clase spam en evaluate_model."""
    texts = [
        "URGENTE gana premio http://promo.com llama 900111222",
        "PREMIO exclusivo 5000 euros http://gana.es",
        "Hola amigo nos vemos hoy en clase",
        "Buenas tardes te paso el archivo luego",
    ]
    labels = ["spam", "spam", "ham", "ham"]

    pipe = build_sms_pipeline(
        classifier_type="logistic_regression", C=1.0, random_state=42
    )
    pipe.fit(texts, labels)

    low_thr = evaluate_model(pipe, texts, labels, model_name="LowThr", threshold=0.01)
    high_thr = evaluate_model(pipe, texts, labels, model_name="HighThr", threshold=0.99)

    assert low_thr["confusion_matrix"]["tp"] + low_thr["confusion_matrix"]["fp"] == len(
        texts
    )
    assert high_thr["confusion_matrix"]["tn"] + high_thr["confusion_matrix"][
        "fn"
    ] == len(texts)


def test_train_and_evaluate_records_class_weight_and_threshold_in_metrics_json(
    tmp_path: Path,
):
    """Valida que class_weight y threshold quedan registrados en metrics.json y generan artefactos."""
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
        class_weight="balanced",
        threshold=0.35,
    )

    assert model_out.exists()
    assert metrics_out.exists()

    data = json.loads(metrics_out.read_text(encoding="utf-8"))
    assert data["training_config"]["class_weight"] == "balanced"
    assert data["training_config"]["threshold"] == 0.35

    loaded_pipe = joblib.load(model_out)
    assert loaded_pipe.predict(["URGENTE gana premio http://banco.com"])[0] in {
        "ham",
        "spam",
    }


def test_train_invalid_options_raise_value_error(tmp_path: Path):
    """Valida que valores fuera de rango o inválidos de threshold y class_weight fallen explícitamente."""
    train_csv, test_csv = _write_small_dataset(tmp_path)

    with pytest.raises(ValueError, match="class_weight"):
        train_and_evaluate(
            output_model_path=str(tmp_path / "m.joblib"),
            output_metrics_path=str(tmp_path / "m.json"),
            train_path=str(train_csv),
            test_path=str(test_csv),
            class_weight="invalid",
        )

    with pytest.raises(ValueError, match="umbral"):
        train_and_evaluate(
            output_model_path=str(tmp_path / "m.joblib"),
            output_metrics_path=str(tmp_path / "m.json"),
            train_path=str(train_csv),
            test_path=str(test_csv),
            threshold=1.5,
        )


def test_train_cli_accepts_class_weight_and_threshold_help():
    """Verifica que el CLI de train.py expone --class-weight y --threshold."""
    proc = subprocess.run(
        [sys.executable, "packages/pipeline/models/train.py", "--help"],
        cwd=_PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "--class-weight" in proc.stdout
    assert "--threshold" in proc.stdout
