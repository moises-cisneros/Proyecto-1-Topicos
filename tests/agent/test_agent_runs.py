"""Unit tests for agent_runs persistence, JSON logging, truncation and key redaction."""

from datetime import datetime, timezone
import io
import json
import logging

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from agent.limits import MAX_MESSAGE_CHARS
from agent.ports import AgentRunRecord, RunRecorder
from agent.schemas import AgentRoute, ToolCall, Verdict
from agent.logging_config import configure_agent_logging
from agent.storage.models import AgentBase, AgentRunModel
from agent.storage.repository import DbRunRecorder


@pytest.fixture()
def sqlite_session_factory():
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


def _build_sample_run(**overrides) -> AgentRunRecord:
    defaults = {
        "run_id": "run-unit-001",
        "created_at": datetime(2026, 1, 15, 12, 0, 0, tzinfo=timezone.utc),
        "user_message": "Urgente: su cuenta ha sido bloqueada, entre a http://phish.test",
        "route": AgentRoute.ANALYZE,
        "reply": "El mensaje presenta señales de phishing.",
        "verdict": Verdict(
            label="spam",
            spam_probability=0.96,
            ham_probability=0.04,
            risk_level="CRÍTICO",
            detected_tokens=["TOKEN_URL"],
            text="Urgente: su cuenta ha sido bloqueada",
        ),
        "tool_calls": [
            ToolCall(
                name="classify_message",
                arguments={"text": "Urgente: su cuenta ha sido bloqueada"},
                status="ok",
                result=Verdict(
                    label="spam",
                    spam_probability=0.96,
                    ham_probability=0.04,
                    risk_level="CRÍTICO",
                    detected_tokens=["TOKEN_URL"],
                ),
                latency_ms=4,
            )
        ],
        "model": "gpt-4o-mini",
        "latency_ms": 120,
        "error": None,
    }
    defaults.update(overrides)
    return AgentRunRecord(**defaults)


def test_db_run_recorder_implements_protocol(sqlite_session_factory):
    stream = io.StringIO()
    logger = configure_agent_logging(stream=stream, logger_name="test.agent.protocol")
    recorder = DbRunRecorder(session_factory=sqlite_session_factory, logger=logger)
    assert isinstance(recorder, RunRecorder)


def test_record_persists_row_in_agent_runs(sqlite_session_factory):
    stream = io.StringIO()
    logger = configure_agent_logging(stream=stream, logger_name="test.agent.persist")
    recorder = DbRunRecorder(session_factory=sqlite_session_factory, logger=logger)
    run = _build_sample_run()

    recorder.record(run)

    with sqlite_session_factory() as session:
        rows = session.query(AgentRunModel).all()
        assert len(rows) == 1
        row = rows[0]
        assert row.run_id == "run-unit-001"
        assert row.route == "analyze"
        assert row.message_chars == len(run.user_message)
        assert row.model == "gpt-4o-mini"
        assert row.latency_ms == 120
        assert row.error is None
        assert row.verdict["label"] == "spam"
        assert len(row.tool_calls) == 1
        assert row.tool_calls[0]["name"] == "classify_message"
        assert row.tool_calls[0]["status"] == "ok"


def test_record_writes_single_json_line_per_run(sqlite_session_factory):
    stream = io.StringIO()
    logger = configure_agent_logging(stream=stream, logger_name="test.agent.json_line")
    recorder = DbRunRecorder(session_factory=sqlite_session_factory, logger=logger)
    run = _build_sample_run(run_id="run-json-42")

    recorder.record(run)

    lines = [line for line in stream.getvalue().splitlines() if line.strip()]
    assert len(lines) == 1
    payload = json.loads(lines[0])
    assert payload["run_id"] == "run-json-42"
    assert payload["route"] == "analyze"
    assert payload["message_chars"] == len(run.user_message)
    assert payload["model"] == "gpt-4o-mini"
    assert payload["latency_ms"] == 120
    assert payload["verdict"]["label"] == "spam"
    assert len(payload["tool_calls"]) == 1


def test_long_texts_are_truncated_to_max_message_chars(sqlite_session_factory):
    stream = io.StringIO()
    logger = configure_agent_logging(stream=stream, logger_name="test.agent.truncate")
    recorder = DbRunRecorder(session_factory=sqlite_session_factory, logger=logger)

    long_text = "A" * 1500
    long_error = "E" * 1600
    run = _build_sample_run(
        run_id="run-long-001",
        user_message=long_text,
        error=long_error,
        verdict=Verdict(
            label="spam",
            spam_probability=0.9,
            ham_probability=0.1,
            risk_level="CRÍTICO",
            detected_tokens=[],
            text=long_text,
        ),
        tool_calls=[
            ToolCall(
                name="classify_message",
                arguments={"text": long_text},
                status="ok",
                result=None,
                latency_ms=2,
            )
        ],
    )

    recorder.record(run)

    with sqlite_session_factory() as session:
        row = session.query(AgentRunModel).filter_by(run_id="run-long-001").one()
        assert row.message_chars == 1500
        assert len(row.error) <= MAX_MESSAGE_CHARS
        assert len(row.verdict["text"]) <= MAX_MESSAGE_CHARS
        assert len(row.tool_calls[0]["arguments"]["text"]) <= MAX_MESSAGE_CHARS

    raw_log = stream.getvalue()
    assert long_text not in raw_log
    assert long_error not in raw_log


def test_secrets_and_api_keys_are_redacted(sqlite_session_factory, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "custom-secret-key-987654")
    stream = io.StringIO()
    logger = configure_agent_logging(stream=stream, logger_name="test.agent.redact")
    recorder = DbRunRecorder(session_factory=sqlite_session_factory, logger=logger)

    run = _build_sample_run(
        run_id="run-secret-001",
        error="Auth failed with sk-proj-abc1234567890xyz and Bearer tok_secret_999 and custom-secret-key-987654",
        tool_calls=[
            ToolCall(
                name="classify_message",
                arguments={"api_key": "AIzaSyD123456789012345678901234567890"},
                status="error",
                result=None,
                latency_ms=3,
            )
        ],
    )

    recorder.record(run)

    with sqlite_session_factory() as session:
        row = session.query(AgentRunModel).filter_by(run_id="run-secret-001").one()
        assert "sk-proj-abc1234567890xyz" not in row.error
        assert "tok_secret_999" not in row.error
        assert "custom-secret-key-987654" not in row.error
        assert "AIzaSyD123456789012345678901234567890" not in json.dumps(row.tool_calls)

    raw_log = stream.getvalue()
    assert "sk-proj-abc1234567890xyz" not in raw_log
    assert "tok_secret_999" not in raw_log
    assert "custom-secret-key-987654" not in raw_log
    assert "AIzaSyD123456789012345678901234567890" not in raw_log


def test_recorder_without_database_logs_json_without_raising():
    stream = io.StringIO()
    logger = configure_agent_logging(stream=stream, logger_name="test.agent.nodb")
    recorder = DbRunRecorder(session_factory=None, database_url="", logger=logger)
    run = _build_sample_run(run_id="run-nodb-001")

    recorder.record(run)

    lines = [line for line in stream.getvalue().splitlines() if line.strip()]
    assert len(lines) == 1
    payload = json.loads(lines[0])
    assert payload["run_id"] == "run-nodb-001"
