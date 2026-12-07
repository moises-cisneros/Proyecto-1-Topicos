"""Integration tests for the 5-case agent matrix using simulated LLM and real API/.joblib/DB."""

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from agent.chain import MISSING_INFO_REPLY, OUT_OF_SCOPE_REPLY, TOOL_ERROR_REPLY
from agent.composition import build_default_app
from agent.config import AgentConfig
from agent.storage.models import AgentBase, AgentRunModel
from agent.storage.repository import DbRunRecorder
from agent.tools.registry import ClassifyToolRunner
from api.main import app as api_app
from tests.agent.fakes import FakeLLMClient


@pytest.fixture(scope="module")
def api_client():
    """In-memory FastAPI TestClient for the prediction API with real .joblib model."""
    with TestClient(api_app) as client:
        yield client


@pytest.fixture()
def test_db():
    """In-memory SQLite session factory for agent_runs verification."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    AgentBase.metadata.create_all(bind=engine)
    factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    try:
        yield factory
    finally:
        AgentBase.metadata.drop_all(bind=engine)
        engine.dispose()


def _make_agent_client(
    llm_responses: list[str],
    tool_runner: ClassifyToolRunner,
    session_factory,
    predict_up: bool = True,
) -> TestClient:
    config = AgentConfig(
        llm_base_url="http://localhost:11434/v1",
        llm_api_key="",
        llm_model="simulated-llm",
        predict_base_url="http://api:8000",
    )
    recorder = DbRunRecorder(session_factory=session_factory)
    app = build_default_app(
        config=config,
        llm_client=FakeLLMClient(llm_responses),
        tool_runner=tool_runner,
        run_recorder=recorder,
        predict_health_checker=lambda: predict_up,
    )
    return TestClient(app)


def test_matrix_case_1_valid_sms_matches_real_predict_endpoint(
    api_client: TestClient, test_db
):
    sms_text = (
        "URGENTE: Su cuenta bancaria ha sido bloqueada. "
        "Ingrese a http://banco-alerta.com o llame al 900123456"
    )
    direct = api_client.post("/predict", json={"text": sms_text})
    assert direct.status_code == 200
    expected_verdict = direct.json()

    agent_client = _make_agent_client(
        llm_responses=[
            f'{{"route": "analyze", "sms_text": "{sms_text}"}}',
            "El mensaje fue clasificado por el modelo real como spam.",
        ],
        tool_runner=ClassifyToolRunner(client=api_client),
        session_factory=test_db,
    )

    response = agent_client.post(
        "/agent/chat",
        json={"message": f"Analiza este SMS: {sms_text}", "history": []},
    )
    assert response.status_code == 200
    data = response.json()

    assert data["route"] == "analyze"
    assert data["verdict"] is not None
    assert data["verdict"]["label"] == expected_verdict["label"]
    assert data["verdict"]["spam_probability"] == expected_verdict["spam_probability"]
    assert data["verdict"]["ham_probability"] == expected_verdict["ham_probability"]
    assert data["verdict"]["risk_level"] == expected_verdict["risk_level"]
    assert data["verdict"]["detected_tokens"] == expected_verdict["detected_tokens"]
    assert data["verdict"]["text"] == expected_verdict["text"]
    assert len(data["tool_calls"]) == 1
    assert data["tool_calls"][0]["name"] == "classify_message"
    assert data["tool_calls"][0]["status"] == "ok"

    with test_db() as session:
        row = (
            session.query(AgentRunModel).filter_by(run_id=data["run_id"]).one_or_none()
        )
        assert row is not None
        assert row.route == "analyze"
        assert row.error is None
        assert row.verdict is not None
        assert row.verdict["label"] == expected_verdict["label"]


def test_matrix_case_2_question_route_without_tool_call(
    api_client: TestClient, test_db
):
    agent_client = _make_agent_client(
        llm_responses=[
            '{"route": "question", "sms_text": null}',
            "El smishing es una técnica de phishing por SMS.",
        ],
        tool_runner=ClassifyToolRunner(client=api_client),
        session_factory=test_db,
    )

    response = agent_client.post(
        "/agent/chat",
        json={
            "message": "¿Qué es el smishing y cómo puedo identificarlo?",
            "history": [],
        },
    )
    assert response.status_code == 200
    data = response.json()

    assert data["route"] == "question"
    assert data["verdict"] is None
    assert data["tool_calls"] == []
    assert "smishing" in data["reply"].lower()

    with test_db() as session:
        row = (
            session.query(AgentRunModel).filter_by(run_id=data["run_id"]).one_or_none()
        )
        assert row is not None
        assert row.route == "question"
        assert row.verdict is None
        assert row.error is None


def test_matrix_case_3_missing_info_route(api_client: TestClient, test_db):
    agent_client = _make_agent_client(
        llm_responses=['{"route": "missing_info", "sms_text": null}'],
        tool_runner=ClassifyToolRunner(client=api_client),
        session_factory=test_db,
    )

    response = agent_client.post(
        "/agent/chat",
        json={"message": "Revisa este mensaje por favor", "history": []},
    )
    assert response.status_code == 200
    data = response.json()

    assert data["route"] == "missing_info"
    assert data["reply"] == MISSING_INFO_REPLY
    assert data["verdict"] is None
    assert data["tool_calls"] == []

    with test_db() as session:
        row = (
            session.query(AgentRunModel).filter_by(run_id=data["run_id"]).one_or_none()
        )
        assert row is not None
        assert row.route == "missing_info"
        assert row.error is None


def test_matrix_case_4_out_of_scope_route(api_client: TestClient, test_db):
    agent_client = _make_agent_client(
        llm_responses=['{"route": "out_of_scope", "sms_text": null}'],
        tool_runner=ClassifyToolRunner(client=api_client),
        session_factory=test_db,
    )

    response = agent_client.post(
        "/agent/chat",
        json={"message": "¿Cuál es la capital de Francia?", "history": []},
    )
    assert response.status_code == 200
    data = response.json()

    assert data["route"] == "out_of_scope"
    assert data["reply"] == OUT_OF_SCOPE_REPLY
    assert data["verdict"] is None
    assert data["tool_calls"] == []

    with test_db() as session:
        row = (
            session.query(AgentRunModel).filter_by(run_id=data["run_id"]).one_or_none()
        )
        assert row is not None
        assert row.route == "out_of_scope"
        assert row.error is None


def test_matrix_case_5_predict_service_down_records_tool_error(test_db):
    def _failing_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    stopped_api_client = httpx.Client(
        base_url="http://stopped-api:8000",
        transport=httpx.MockTransport(_failing_handler),
    )
    try:
        agent_client = _make_agent_client(
            llm_responses=[
                '{"route": "analyze", "sms_text": "Ganaste un premio en http://bit.ly/123"}',
                "ESTE MENSAJE NO DEBE USARSE",
            ],
            tool_runner=ClassifyToolRunner(client=stopped_api_client),
            session_factory=test_db,
            predict_up=False,
        )

        health = agent_client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "DEGRADED"

        response = agent_client.post(
            "/agent/chat",
            json={
                "message": "Analiza este SMS: Ganaste un premio en http://bit.ly/123",
                "history": [],
            },
        )
        assert response.status_code == 200
        data = response.json()

        assert data["route"] == "tool_error"
        assert data["reply"] == TOOL_ERROR_REPLY
        assert data["verdict"] is None
        assert len(data["tool_calls"]) == 1
        assert data["tool_calls"][0]["status"] == "error"
        assert data["tool_calls"][0]["result"] is None

        with test_db() as session:
            row = (
                session.query(AgentRunModel)
                .filter_by(run_id=data["run_id"])
                .one_or_none()
            )
            assert row is not None
            assert row.route == "tool_error"
            assert row.verdict is None
            assert row.error == "tool_error"
    finally:
        stopped_api_client.close()


@pytest.mark.real_llm
def test_matrix_live_real_llm(monkeypatch):
    """Manual verification against live agent + real LLM + real API services."""
    import os

    from scripts.run_agent_matrix import run_live_matrix

    del monkeypatch
    agent_url = os.getenv("AGENT_BASE_URL", "http://localhost:8091")
    stop_cmd = os.getenv("AGENT_MATRIX_STOP_PREDICT_CMD") or None
    start_cmd = os.getenv("AGENT_MATRIX_START_PREDICT_CMD") or None
    evidence = run_live_matrix(
        agent_url=agent_url,
        stop_predict_cmd=stop_cmd,
        start_predict_cmd=start_cmd,
    )
    assert len(evidence["cases"]) == 5
    assert evidence["all_passed"] is True
