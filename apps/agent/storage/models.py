"""SQLAlchemy ORM model for the agent_runs table."""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Column, DateTime, Integer, JSON, String, Text
from sqlalchemy.orm import declarative_base

AgentBase = declarative_base()


class AgentRunModel(AgentBase):
    """ORM entity for persisted agent run traces."""

    __tablename__ = "agent_runs"

    run_id = Column(String(128), primary_key=True, index=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    route = Column(String(32), nullable=False, index=True)
    message_chars = Column(Integer, nullable=False, default=0)
    tool_calls = Column(JSON, nullable=False, default=list)
    verdict = Column(JSON, nullable=True)
    error = Column(Text, nullable=True)
    model = Column(String(128), nullable=False, default="")
    latency_ms = Column(Integer, nullable=False, default=0)

    def to_dict(self) -> dict[str, Any]:
        """Serializes the ORM row into a plain dictionary."""
        return {
            "run_id": self.run_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "route": self.route,
            "message_chars": self.message_chars,
            "tool_calls": self.tool_calls or [],
            "verdict": self.verdict,
            "error": self.error,
            "model": self.model,
            "latency_ms": self.latency_ms,
        }
