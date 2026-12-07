#!/usr/bin/env python3
"""Pruebas de integración para ml/scripts/evaluate_challenge.py (HU-15)."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from ml.scripts.evaluate_challenge import DEFAULT_MODEL_PATH, evaluate_challenge

ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = ROOT / "ml/scripts/evaluate_challenge.py"


def _subprocess_env() -> dict[str, str]:
    env = os.environ.copy()
    pythonpath_parts = [str(ROOT), str(ROOT / "packages"), str(ROOT / "apps")]
    if env.get("PYTHONPATH"):
        pythonpath_parts.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(pythonpath_parts)
    return env


def test_evaluate_challenge_returns_metrics_for_both_splits():
    assert DEFAULT_MODEL_PATH.is_file(), f"No existe el modelo: {DEFAULT_MODEL_PATH}"
    results = evaluate_challenge()

    assert "splits" in results
    assert set(results["splits"].keys()) == {"challenge_dev", "challenge_final"}

    for split_name, metrics in results["splits"].items():
        assert 0.0 <= metrics["spam_recall"] <= 1.0, (
            f"spam_recall fuera de rango en {split_name}"
        )
        assert 0.0 <= metrics["false_positive_rate"] <= 1.0, (
            f"FPR fuera de rango en {split_name}"
        )
        cm = metrics["confusion_matrix"]
        assert cm["tn"] + cm["fp"] + cm["fn"] + cm["tp"] == metrics["total_samples"]


def test_evaluate_challenge_cli_text_output():
    proc = subprocess.run(
        [sys.executable, str(SCRIPT_PATH)],
        cwd=str(ROOT),
        env=_subprocess_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Error en CLI: {proc.stderr}"
    assert "challenge_dev" in proc.stdout
    assert "challenge_final" in proc.stdout
    assert "spam_recall=" in proc.stdout
    assert "fpr=" in proc.stdout


def test_evaluate_challenge_cli_json_and_split_filter():
    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "--split",
            "dev",
            "--threshold",
            "0.4",
            "--json",
        ],
        cwd=str(ROOT),
        env=_subprocess_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Error en CLI JSON: {proc.stderr}"
    payload = json.loads(proc.stdout)
    assert payload["threshold"] == 0.4
    assert list(payload["splits"].keys()) == ["challenge_dev"]
    assert payload["splits"]["challenge_dev"]["total_samples"] >= 15


def test_evaluate_challenge_invalid_threshold_raises():
    with pytest.raises(ValueError, match="umbral"):
        evaluate_challenge(splits=["dev"], threshold=1.5)
