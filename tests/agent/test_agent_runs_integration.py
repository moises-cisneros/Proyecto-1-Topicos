"""Integration tests for DbRunRecorder persistence and database-down degradation."""

from datetime import datetime, timezone
import io
import json

from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from agent.logging_config import configure_agent_logging
from agent.ports import AgentRunRecord
from agent.schemas import AgentRoute, ToolCall, Verdict
from agent.storage.models import AgentBase, AgentRunModel
from agent.storage.repository import DbRunRecorder


def _sample_run(run_id: str) -> AgentRunRecord:
    return AgentRunRecord(
        run_id=run_id,
        created_at=datetime.now(timezone.utc),
        user_message="Gana un premio reclamando en http://premio.example",
        route=AgentRoute.ANALYZE,
        reply="Detectado como spam.",
        verdict=Verdict(
            label="spam",
            spam_probability=0.94,
            ham_probability=0.06,
            risk_level="CRÍTICO",
            detected_tokens=["TOKEN_URL"],
        ),
        tool_calls=[
            ToolCall(
                name="classify_message",
                arguments={"text": "Gana un premio"},
                status="ok",
                result=None,
                latency_ms=5,
            )
        ],
        model="gpt-4o-mini",
        latency_ms=85,
        error=None,
    )


def test_integration_record_creates_db_row_and_json_log_with_same_run_id():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    AgentBase.metadata.create_all(bind=engine)
    factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    stream = io.StringIO()
    logger = configure_agent_logging(stream=stream, logger_name="test.agent.int.ok")
    recorder = DbRunRecorder(session_factory=factory, logger=logger)

    run = _sample_run("run-int-001")
    recorder.record(run)

    with factory() as session:
        row = session.query(AgentRunModel).filter_by(run_id="run-int-001").one_or_none()
        assert row is not None
        assert row.route == "analyze"
        assert row.tool_calls[0]["status"] == "ok"

    lines = [line for line in stream.getvalue().splitlines() if line.strip()]
    assert len(lines) == 1
    log_entry = json.loads(lines[0])
    assert log_entry["run_id"] == row.run_id == "run-int-001"

    AgentBase.metadata.drop_all(bind=engine)
    engine.dispose()


def test_integration_db_down_does_not_raise_and_logs_persistence_error():
    class BrokenSession:
        def add(self, obj):
            pass

        def commit(self):
            raise OperationalError("INSERT", {}, Exception("connection refused"))

        def rollback(self):
            pass

        def close(self):
            pass

    def broken_factory():
        return BrokenSession()

    stream = io.StringIO()
    logger = configure_agent_logging(stream=stream, logger_name="test.agent.int.down")
    recorder = DbRunRecorder(session_factory=broken_factory, logger=logger)

    run = _sample_run("run-int-down-001")
    recorder.record(run)

    lines = [line for line in stream.getvalue().splitlines() if line.strip()]
    assert len(lines) == 1
    log_entry = json.loads(lines[0])
    assert log_entry["run_id"] == "run-int-down-001"
    assert "db_error" in log_entry and log_entry["db_error"]
    assert "connection refused" in log_entry["db_error"]


def test_integration_unreachable_postgres_url_degrades_gracefully():
    stream = io.StringIO()
    logger = configure_agent_logging(stream=stream, logger_name="test.agent.int.pg")
    recorder = DbRunRecorder(
        database_url="postgresql://agent_user:super_secret_pw@127.0.0.1:59999/agent_db",
        logger=logger,
    )

    run = _sample_run("run-int-pg-001")
    recorder.record(run)

    raw_log = stream.getvalue()
    lines = [line for line in raw_log.splitlines() if line.strip()]
    assert len(lines) == 1
    log_entry = json.loads(lines[0])
    assert log_entry["run_id"] == "run-int-pg-001"
    assert "super_secret_pw" not in raw_log
