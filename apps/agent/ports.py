"""Ports of the agent service. Adapters live in other modules; fakes in tests/agent/fakes.py."""

from datetime import datetime
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, Field

from agent.schemas import (
    AgentChatRequest,
    AgentChatResponse,
    AgentRoute,
    ToolCall,
    Verdict,
)


class AgentRunRecord(BaseModel):
    """Persisted trace of one agent run."""

    run_id: str
    created_at: datetime
    user_message: str
    route: AgentRoute
    reply: str
    verdict: Verdict | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    model: str = ""
    latency_ms: int = 0
    error: str | None = None


class LLMUnavailableError(RuntimeError):
    """Raised by an LLMClient when the provider cannot produce a reply (timeout, HTTP error, bad payload)."""


@runtime_checkable
class LLMClient(Protocol):
    """Chat completion client. Roles in messages are 'system', 'user' or 'assistant'."""

    def complete(self, messages: list[dict[str, str]], json_mode: bool) -> str:
        """Return the reply text; with json_mode=True it is bare JSON, without a Markdown fence.

        Raises LLMUnavailableError when the provider fails.
        """
        ...


@runtime_checkable
class ToolRunner(Protocol):
    """Runs one registered tool and returns its record."""

    def run(
        self, name: str, arguments: dict[str, Any], user_message: str
    ) -> ToolCall: ...


@runtime_checkable
class RunRecorder(Protocol):
    """Persists run records. Implementations must never raise."""

    def record(self, run: AgentRunRecord) -> None: ...


@runtime_checkable
class AgentService(Protocol):
    """Handles one chat turn."""

    def handle(self, request: AgentChatRequest) -> AgentChatResponse: ...
