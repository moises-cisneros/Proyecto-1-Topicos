"""Router-based implementation of the AgentService port."""

import time
import uuid
from datetime import UTC, datetime

from agent.chain import LLM_UNAVAILABLE_ERROR, execute_chain
from agent.limits import MAX_HISTORY_TURNS
from agent.ports import AgentRunRecord, LLMClient, RunRecorder, ToolRunner
from agent.schemas import AgentChatRequest, AgentChatResponse


class RouterAgentService:
    """Orchestrates router classification, tool execution, specialist reply, and run recording."""

    def __init__(
        self,
        llm: LLMClient,
        tool_runner: ToolRunner,
        run_recorder: RunRecorder,
        model: str = "default",
    ):
        self._llm = llm
        self._tool_runner = tool_runner
        self._run_recorder = run_recorder
        self._model = model

    def handle(self, request: AgentChatRequest) -> AgentChatResponse:
        """Handle one chat turn and persist its trace."""
        start = time.perf_counter()
        run_id = str(uuid.uuid4())
        history = request.history[-MAX_HISTORY_TURNS:]
        reset_runner = getattr(self._tool_runner, "reset", None)
        if callable(reset_runner):
            reset_runner()

        result = execute_chain(
            llm=self._llm,
            tool_runner=self._tool_runner,
            user_message=request.message,
            history=history,
        )

        latency_ms = int((time.perf_counter() - start) * 1000)
        record = AgentRunRecord(
            run_id=run_id,
            created_at=datetime.now(UTC),
            user_message=request.message,
            route=result.route,
            reply=result.reply,
            verdict=result.verdict,
            tool_calls=result.tool_calls,
            model=self._model,
            latency_ms=latency_ms,
            error=result.error,
        )
        try:
            self._run_recorder.record(record)
        except Exception:
            pass

        return AgentChatResponse(
            reply=result.reply,
            route=result.route,
            verdict=result.verdict,
            tool_calls=result.tool_calls,
            run_id=run_id,
            model=self._model,
            latency_ms=latency_ms,
            # Other markers (tool_error, invalid_router_json) stay in the run log only.
            error=result.error if result.error == LLM_UNAVAILABLE_ERROR else None,
        )
