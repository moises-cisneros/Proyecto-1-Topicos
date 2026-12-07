"""Unit tests for the agent composition root and environment wiring."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from agent.composition import build_default_app, build_default_service
from agent.llm_client import OpenAILLMClient
from agent.main import app as main_app
from agent.service import RouterAgentService
from agent.storage.repository import DbRunRecorder
from agent.tools.registry import ClassifyToolRunner
from tests.agent.fakes import FakeLLMClient


def test_build_default_service_uses_env_values(monkeypatch):
    for var in ("LLM_API_KEY", "AGENT_DATABASE_URL"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("LLM_BASE_URL", "http://llm.example/v1")
    monkeypatch.setenv("LLM_MODEL", "env-model")
    monkeypatch.setenv("PREDICT_BASE_URL", "http://predict.example")

    service = build_default_service()

    assert isinstance(service, RouterAgentService)
    assert isinstance(service._llm, OpenAILLMClient)
    assert service._llm.base_url == "http://llm.example/v1"
    assert service._llm.model == "env-model"
    assert service._llm._api_key == ""
    assert isinstance(service._tool_runner, ClassifyToolRunner)
    assert service._tool_runner._base_url == "http://predict.example"
    assert isinstance(service._run_recorder, DbRunRecorder)
    assert service._run_recorder._session_factory is None
    assert service._model == "env-model"


def test_build_default_service_wires_remote_provider_and_sqlite_from_env(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "https://llm-remote.example/v1")
    monkeypatch.setenv("LLM_API_KEY", "remote-secret-key")
    monkeypatch.setenv("LLM_MODEL", "remote-model")
    monkeypatch.setenv("PREDICT_BASE_URL", "http://localhost:8090")
    monkeypatch.setenv("AGENT_DATABASE_URL", "sqlite:///:memory:")

    service = build_default_service()

    assert isinstance(service._llm, OpenAILLMClient)
    assert service._llm.base_url == "https://llm-remote.example/v1"
    assert service._llm._api_key == "remote-secret-key"
    assert service._llm.model == "remote-model"
    assert isinstance(service._tool_runner, ClassifyToolRunner)
    assert service._tool_runner._base_url == "http://localhost:8090"
    assert isinstance(service._run_recorder, DbRunRecorder)
    assert service._run_recorder._session_factory is not None
    assert service._model == "remote-model"


def test_build_default_service_respects_explicit_llm_model(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://localhost:11434/v1")
    monkeypatch.setenv("LLM_MODEL", "qwen2.5:7b")
    monkeypatch.delenv("AGENT_DATABASE_URL", raising=False)

    service = build_default_service()

    assert service._llm.model == "qwen2.5:7b"
    assert service._model == "qwen2.5:7b"


def test_build_default_app_wires_service_and_routes(monkeypatch):
    monkeypatch.delenv("AGENT_DATABASE_URL", raising=False)
    fake_llm = FakeLLMClient(['{"route": "out_of_scope", "sms_text": null}'])
    app = build_default_app(
        llm_client=fake_llm,
        predict_health_checker=lambda: True,
        database_url="",
    )

    assert isinstance(app, FastAPI)
    client = TestClient(app)

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "UP"

    chat = client.post(
        "/agent/chat",
        json={"message": "¿Cuál es la capital de Francia?", "history": []},
    )
    assert chat.status_code == 200
    assert chat.json()["route"] == "out_of_scope"


def test_main_app_is_wired_with_default_service():
    route_paths = {route.path for route in main_app.routes}
    assert "/health" in route_paths
    assert "/agent/chat" in route_paths


def test_build_default_service_wires_json_mode_from_env(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://llm.example/v1")
    monkeypatch.setenv("LLM_MODEL", "env-model")
    monkeypatch.setenv("PREDICT_BASE_URL", "http://predict.example")
    monkeypatch.delenv("AGENT_DATABASE_URL", raising=False)

    monkeypatch.setenv("LLM_JSON_MODE", "off")
    assert build_default_service()._llm.json_mode_enabled is False

    monkeypatch.setenv("LLM_JSON_MODE", "on")
    assert build_default_service()._llm.json_mode_enabled is True


def test_build_default_service_passes_reasoning_effort(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://llm.example/v1")
    monkeypatch.setenv("LLM_MODEL", "env-model")
    monkeypatch.setenv("PREDICT_BASE_URL", "http://predict.example")
    monkeypatch.delenv("AGENT_DATABASE_URL", raising=False)

    monkeypatch.setenv("LLM_REASONING_EFFORT", "false")
    assert build_default_service()._llm.reasoning_effort == "none"

    monkeypatch.delenv("LLM_REASONING_EFFORT")
    assert build_default_service()._llm.reasoning_effort is None
