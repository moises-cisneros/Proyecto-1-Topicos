"""Prompt chaining execution for the SMS Sentinel agent."""

from collections.abc import Sequence
from dataclasses import dataclass, field

from agent.limits import MAX_TOOL_CALLS
from agent.ports import LLMClient, ToolRunner
from agent.prompts.analyze import build_analyze_messages
from agent.prompts.question import build_question_messages
from agent.router import IntentRouter
from agent.schemas import AgentRoute, HistoryTurn, ToolCall, Verdict

MISSING_INFO_REPLY = (
    "Por favor, pega el texto completo del mensaje SMS que quieres analizar "
    "para poder evaluarlo."
)

OUT_OF_SCOPE_REPLY = (
    "Solo puedo ayudarte a analizar mensajes SMS para detectar spam o smishing "
    "y a responder preguntas sobre seguridad en mensajería SMS."
)

TOOL_ERROR_REPLY = (
    "No fue posible completar el análisis porque el servicio de clasificación "
    "no respondió correctamente. Inténtalo de nuevo más tarde."
)

FALLBACK_REPLY = (
    "No pude interpretar tu solicitud en este momento. Puedes pegar un SMS para "
    "analizarlo o hacer una pregunta sobre smishing y detección de spam."
)


@dataclass(frozen=True)
class ChainResult:
    """Outcome of executing the router and specialist chain for one turn."""

    route: AgentRoute
    reply: str
    verdict: Verdict | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    error: str | None = None


def execute_chain(
    llm: LLMClient,
    tool_runner: ToolRunner,
    user_message: str,
    history: Sequence[HistoryTurn] | None = None,
) -> ChainResult:
    """Run intent classification -> optional tool execution -> specialist reply."""
    router = IntentRouter(llm)
    decision = router.route(user_message, history)

    if decision.route == AgentRoute.ANALYZE:
        return _run_analyze_chain(
            llm=llm,
            tool_runner=tool_runner,
            user_message=user_message,
            sms_text=decision.sms_text or "",
            history=history,
        )

    if decision.route == AgentRoute.QUESTION:
        messages = build_question_messages(user_message, history)
        reply = llm.complete(messages, json_mode=False)
        return ChainResult(route=AgentRoute.QUESTION, reply=reply)

    if decision.route == AgentRoute.MISSING_INFO:
        return ChainResult(route=AgentRoute.MISSING_INFO, reply=MISSING_INFO_REPLY)

    if decision.route == AgentRoute.OUT_OF_SCOPE:
        return ChainResult(route=AgentRoute.OUT_OF_SCOPE, reply=OUT_OF_SCOPE_REPLY)

    return ChainResult(
        route=AgentRoute.FALLBACK,
        reply=FALLBACK_REPLY,
        error="invalid_router_json",
    )


def _run_analyze_chain(
    llm: LLMClient,
    tool_runner: ToolRunner,
    user_message: str,
    sms_text: str,
    history: Sequence[HistoryTurn] | None,
) -> ChainResult:
    if MAX_TOOL_CALLS < 1:
        return ChainResult(
            route=AgentRoute.TOOL_ERROR,
            reply=TOOL_ERROR_REPLY,
            error="tool_call_limit_exceeded",
        )

    tool_call = tool_runner.run(
        "classify_message", {"message_to_analyze": sms_text}, user_message
    )
    if tool_call.status != "ok" or tool_call.result is None:
        return ChainResult(
            route=AgentRoute.TOOL_ERROR,
            reply=TOOL_ERROR_REPLY,
            verdict=None,
            tool_calls=[tool_call],
            error=f"tool_{tool_call.status}",
        )

    verdict = tool_call.result
    messages = build_analyze_messages(
        user_message=user_message,
        sms_text=sms_text,
        verdict=verdict,
        history=history,
    )
    reply = llm.complete(messages, json_mode=False)
    return ChainResult(
        route=AgentRoute.ANALYZE,
        reply=reply,
        verdict=verdict,
        tool_calls=[tool_call],
    )
