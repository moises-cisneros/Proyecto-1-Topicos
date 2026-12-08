"""Test doubles for the agent ports. Each one satisfies the signature of its Protocol."""

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from agent.ports import AgentRunRecord
from agent.schemas import (
    AgentChatRequest,
    AgentChatResponse,
    AgentRoute,
    ToolCall,
    Verdict,
)


class FakeLLMClient:
    """Returns scripted responses (or raises scripted exceptions) in order; repeats last."""

    def __init__(self, responses: Sequence[str | BaseException]):
        self.responses: list[str | BaseException] = list(responses)
        self.calls: list[dict[str, Any]] = []

    def complete(self, messages: list[dict[str, str]], json_mode: bool) -> str:
        self.calls.append({"messages": messages, "json_mode": json_mode})
        index = min(len(self.calls) - 1, len(self.responses) - 1)
        item = self.responses[index]
        if isinstance(item, BaseException):
            raise item
        return item


class FakeToolRunner:
    """Returns a fixed verdict for classify_message."""

    def __init__(self, verdict: Verdict | None = None, status: str = "ok"):
        self.verdict = verdict or Verdict(
            label="spam",
            spam_probability=0.97,
            ham_probability=0.03,
            risk_level="CRÍTICO",
            detected_tokens=["premio"],
            text="",
        )
        self.status = status
        self.calls: list[tuple[str, dict[str, Any], str]] = []

    def run(self, name: str, arguments: dict[str, Any], user_message: str) -> ToolCall:
        self.calls.append((name, arguments, user_message))
        result = self.verdict if self.status == "ok" else None
        return ToolCall(
            name="classify_message",
            arguments=arguments,
            status=self.status,
            result=result,
            latency_ms=1,
        )


class InMemoryRunRecorder:
    """Keeps run records in a list. Never raises."""

    def __init__(self):
        self.runs: list[AgentRunRecord] = []

    def record(self, run: AgentRunRecord) -> None:
        self.runs.append(run)


class FakeAgentService:
    """Answers with a canned response per route; the route is chosen with `route`."""

    def __init__(self, route: AgentRoute = AgentRoute.ANALYZE):
        self.route = route
        self.requests: list[AgentChatRequest] = []

    def handle(self, request: AgentChatRequest) -> AgentChatResponse:
        self.requests.append(request)
        return AgentChatResponse(
            reply=f"fake reply for route {self.route.value}",
            route=self.route,
            verdict=None,
            tool_calls=[],
            run_id="fake-run",
            model="fake-model",
            latency_ms=0,
        )


def sample_record() -> AgentRunRecord:
    return AgentRunRecord(
        run_id="fake-run",
        created_at=datetime.now(UTC),
        user_message="hola",
        route=AgentRoute.FALLBACK,
        reply="hola",
    )
