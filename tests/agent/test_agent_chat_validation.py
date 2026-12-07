"""Integration tests for POST /agent/chat validation and service delegation."""

from fastapi.testclient import TestClient

from agent.limits import MAX_HISTORY_TURNS, MAX_MESSAGE_CHARS
from agent.main import create_app
from agent.schemas import AgentRoute
from tests.agent.fakes import FakeAgentService


def test_agent_chat_returns_503_when_service_is_none():
    app = create_app(service=None, predict_health_checker=lambda: True)
    client = TestClient(app)

    response = client.post("/agent/chat", json={"message": "Hola", "history": []})
    assert response.status_code == 503


def test_agent_chat_delegates_to_injected_service():
    fake_service = FakeAgentService(route=AgentRoute.ANALYZE)
    app = create_app(service=fake_service, predict_health_checker=lambda: True)
    client = TestClient(app)

    response = client.post(
        "/agent/chat",
        json={"message": "Gana un premio en http://bit.ly/123", "history": []},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["route"] == "analyze"
    assert len(fake_service.requests) == 1


def test_agent_chat_returns_422_on_empty_message():
    app = create_app(service=FakeAgentService(), predict_health_checker=lambda: True)
    client = TestClient(app)

    response = client.post("/agent/chat", json={"message": "", "history": []})
    assert response.status_code == 422


def test_agent_chat_returns_422_on_message_over_limit():
    app = create_app(service=FakeAgentService(), predict_health_checker=lambda: True)
    client = TestClient(app)

    response = client.post(
        "/agent/chat",
        json={"message": "x" * (MAX_MESSAGE_CHARS + 1), "history": []},
    )
    assert response.status_code == 422


def test_agent_chat_returns_422_on_history_over_limit():
    app = create_app(service=FakeAgentService(), predict_health_checker=lambda: True)
    client = TestClient(app)

    history = [
        {"role": "user", "content": f"msg {i}"} for i in range(MAX_HISTORY_TURNS + 1)
    ]
    response = client.post("/agent/chat", json={"message": "Hola", "history": history})
    assert response.status_code == 422


def test_agent_chat_returns_422_on_invalid_history_role():
    app = create_app(service=FakeAgentService(), predict_health_checker=lambda: True)
    client = TestClient(app)

    response = client.post(
        "/agent/chat",
        json={"message": "Hola", "history": [{"role": "assistant", "content": "no"}]},
    )
    assert response.status_code == 422
