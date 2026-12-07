"""Integration tests comparing ClassifyToolRunner against in-memory POST /predict."""

import pytest
from fastapi.testclient import TestClient

from agent.tools.registry import ClassifyToolRunner
from api.main import app


@pytest.fixture(scope="module")
def api_client():
    """In-memory FastAPI TestClient with real .joblib pipeline loaded via lifespan."""
    with TestClient(app) as client:
        yield client


@pytest.mark.parametrize(
    "sms_text",
    [
        "URGENTE: Su cuenta bancaria ha sido bloqueada. Ingrese a http://banco-alerta.com o llame al 900123456",
        "Hola mamá, llego a cenar a las ocho de la noche, compra pan por favor.",
    ],
)
def test_classify_tool_matches_predict_endpoint_field_by_field(
    api_client: TestClient, sms_text: str
):
    """Verify ClassifyToolRunner verdict matches real in-memory POST /predict field by field."""
    health = api_client.get("/health")
    assert health.status_code == 200
    assert health.json()["model_loaded"] is True

    direct_response = api_client.post("/predict", json={"text": sms_text})
    assert direct_response.status_code == 200
    expected = direct_response.json()

    runner = ClassifyToolRunner(client=api_client)
    tool_call = runner.run(
        name="classify_message",
        arguments={"message_to_analyze": sms_text},
        user_message=f"Por favor analiza este SMS: {sms_text}",
    )

    assert tool_call.status == "ok"
    assert tool_call.result is not None
    assert tool_call.result.label == expected["label"]
    assert tool_call.result.spam_probability == expected["spam_probability"]
    assert tool_call.result.ham_probability == expected["ham_probability"]
    assert tool_call.result.risk_level == expected["risk_level"]
    assert tool_call.result.detected_tokens == expected["detected_tokens"]
    assert tool_call.result.text == expected["text"]
