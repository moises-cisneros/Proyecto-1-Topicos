"""RunRecorder implementation backed by SQLAlchemy and JSON-line logging."""

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from agent.logging_config import (
    build_run_log_payload,
    configure_agent_logging,
    sanitize_text,
    sanitize_value,
)
from agent.ports import AgentRunRecord
from agent.storage.models import AgentBase, AgentRunModel


def _create_session_factory(
    database_url: str,
) -> tuple[Callable[[], Session] | None, str | None]:
    """Creates a SQLAlchemy session factory without raising on connection errors."""
    if not database_url:
        return None, None

    kwargs: dict[str, Any] = {"pool_pre_ping": True}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["connect_args"] = {"connect_timeout": 2}

    try:
        engine = create_engine(database_url, **kwargs)
        AgentBase.metadata.create_all(bind=engine)
        return sessionmaker(autocommit=False, autoflush=False, bind=engine), None
    except Exception as exc:
        return None, sanitize_text(str(exc))


class DbRunRecorder:
    """Persists AgentRunRecord in agent_runs and always emits one JSON log line.

    Degrades gracefully when PostgreSQL is unavailable: never raises from record().
    """

    def __init__(
        self,
        session_factory: Callable[[], Session] | None = None,
        database_url: str | None = None,
        logger: logging.Logger | None = None,
    ) -> None:
        self._logger = logger or configure_agent_logging()
        self._init_error: str | None = None

        if session_factory is not None:
            self._session_factory: Callable[[], Session] | None = session_factory
        else:
            resolved_url = (
                os.getenv("AGENT_DATABASE_URL", "")
                if database_url is None
                else database_url
            )
            self._session_factory, self._init_error = _create_session_factory(
                resolved_url.strip()
            )

    def record(self, run: AgentRunRecord) -> None:
        """Persists run metadata to DB when available and writes one JSON log line."""
        db_error: str | None = self._init_error

        if self._session_factory is not None:
            session: Session | None = None
            try:
                session = self._session_factory()
                row = AgentRunModel(
                    run_id=run.run_id,
                    created_at=run.created_at,
                    route=run.route.value,
                    message_chars=len(run.user_message),
                    tool_calls=sanitize_value(
                        [tc.model_dump() for tc in run.tool_calls]
                    ),
                    verdict=sanitize_value(run.verdict.model_dump())
                    if run.verdict is not None
                    else None,
                    error=sanitize_text(run.error) if run.error is not None else None,
                    model=run.model,
                    latency_ms=run.latency_ms,
                )
                session.add(row)
                session.commit()
                db_error = None
            except Exception as exc:
                db_error = sanitize_text(str(exc))
                if session is not None:
                    try:
                        session.rollback()
                    except Exception:
                        pass
            finally:
                if session is not None:
                    try:
                        session.close()
                    except Exception:
                        pass

        try:
            payload = build_run_log_payload(run, db_error=db_error)
            if db_error:
                self._logger.error("agent_run_db_error", extra={"run_payload": payload})
            else:
                self._logger.info("agent_run_recorded", extra={"run_payload": payload})
        except Exception:
            # RunRecorder contract: must never raise.
            pass
