"""Contract schemas of the agent service (single source of names).

Any rename must also be applied to scripts/contract_map.py and
apps/web/src/services/agentTypes.ts in the same pull request.
"""

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field

from agent.limits import MAX_HISTORY_TURNS, MAX_MESSAGE_CHARS


class AgentRoute(str, Enum):
    """Route taken by the agent router for one conversation turn."""

    ANALYZE = "analyze"
    QUESTION = "question"
    MISSING_INFO = "missing_info"
    OUT_OF_SCOPE = "out_of_scope"
    TOOL_ERROR = "tool_error"
    FALLBACK = "fallback"


class HistoryTurn(BaseModel):
    """One previous turn of the conversation."""

    role: Literal["user", "agent"]
    content: str


class Verdict(BaseModel):
    """Classification verdict returned by the classify_message tool."""

    label: str
    spam_probability: float
    ham_probability: float
    risk_level: str
    detected_tokens: list[str] = Field(default_factory=list)
    text: str = ""


class ToolCall(BaseModel):
    """Record of one tool invocation made during a turn."""

    name: Literal["classify_message"]
    arguments: dict[str, Any] = Field(default_factory=dict)
    status: Literal["ok", "error", "timeout"]
    result: Verdict | None = None
    latency_ms: int = 0


class AgentChatRequest(BaseModel):
    """Input of POST /agent/chat."""

    message: str = Field(..., min_length=1, max_length=MAX_MESSAGE_CHARS)
    history: list[HistoryTurn] = Field(
        default_factory=list, max_length=MAX_HISTORY_TURNS
    )


class AgentChatResponse(BaseModel):
    """Output of POST /agent/chat."""

    reply: str
    route: AgentRoute
    verdict: Verdict | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    run_id: str
    model: str
    latency_ms: int
    error: str | None = Field(
        default=None,
        description=(
            "Degradation marker; 'llm_unavailable' when the LLM provider failed and "
            "the reply is a fixed or deterministic fallback."
        ),
    )


class AgentHealthResponse(BaseModel):
    """Output of GET /health of the agent service."""

    status: str = "UP"
    model: str = ""
    version: str = "1.0.0"
    timestamp: str
