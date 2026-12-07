"""Integration tests for GET /health of the agent service."""

from fastapi.testclient import TestClient

from agent.config import AgentConfig
from agent.main import create_app


def test_agent_health_reports_model_and_predict_up():
    config = AgentConfig(
        llm_base_url="http://localhost:11434/v1",
        llm_api_key="",
        llm_model="test-model",
        predict_base_url="http://api:8000",
    )
    app = create_app(config=config, predict_health_checker=lambda: True)
    client = TestClient(app)

    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "UP"
    assert data["model"] == "test-model"
    assert data["version"] == "1.0.0"
    assert "timestamp" in data


def test_agent_health_reports_degraded_when_predict_unreachable():
    config = AgentConfig(
        llm_base_url="https://llm-remote.example/v1",
        llm_api_key="dummy-key",
        llm_model="test-remote-model",
        predict_base_url="http://api:8000",
    )
    app = create_app(config=config, predict_health_checker=lambda: False)
    client = TestClient(app)

    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "DEGRADED"
    assert data["model"] == "test-remote-model"
