"""Pruebas de integración para los 9 ejemplos web y el caso del BUG #22 en POST /predict."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import app

ROOT = Path(__file__).resolve().parent.parent
SAMPLES_PATH = ROOT / "resources/example/samples.json"
BUG_22_TEXT = "Premio exclusivo de 1000 dólares en http://ganadores.com reclama ya"


@pytest.fixture(scope="module")
def client():
    """Cliente de prueba de FastAPI con ciclo de vida lifespan ejecutado."""
    with TestClient(app) as test_client:
        yield test_client


def test_web_examples_and_bug22_predict_risk_levels(client: TestClient):
    """Los 9 ejemplos de samples.json y el mensaje del BUG #22 obtienen la etiqueta y riesgo esperados."""
    payload = json.loads(SAMPLES_PATH.read_text(encoding="utf-8"))

    # 1. Ejemplo forense por defecto (spam crítico)
    res_default = client.post(
        "/predict", json={"text": payload["default_forensic_sample"]}
    )
    assert res_default.status_code == 200
    data_default = res_default.json()
    assert data_default["label"] == "spam"
    assert data_default["risk_level"] == "CRÍTICO"

    # 2. Ocho ejemplos de la interfaz web
    samples = payload["samples"]
    assert len(samples) == 8
    for sample in samples:
        res = client.post("/predict", json={"text": sample["text"]})
        assert res.status_code == 200, f"Error en {sample['id']}: {res.text}"
        data = res.json()
        expected_label = sample["type"]
        expected_risk = "CRÍTICO" if expected_label == "spam" else "BAJO"
        assert data["label"] == expected_label, (
            f"Etiqueta inesperada para {sample['id']}: {data}"
        )
        assert data["risk_level"] == expected_risk, (
            f"Riesgo inesperado para {sample['id']}: {data}"
        )

    # 3. Mensaje del BUG #22
    res_bug = client.post("/predict", json={"text": BUG_22_TEXT})
    assert res_bug.status_code == 200
    data_bug = res_bug.json()
    assert data_bug["label"] == "spam"
    assert data_bug["risk_level"] in {"MEDIO", "CRÍTICO"}
