"""Prompt chaining execution for the SMS Sentinel agent."""

from collections.abc import Sequence
from dataclasses import dataclass, field

from agent.limits import MAX_TOOL_CALLS
from agent.ports import LLMClient, LLMUnavailableError, ToolRunner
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

# The only run error exposed in the public chat response: the LLM provider failed.
LLM_UNAVAILABLE_ERROR = "llm_unavailable"

LLM_UNAVAILABLE_REPLY = (
    "El asistente de lenguaje no está disponible temporalmente. "
    "Inténtalo de nuevo en unos momentos."
)


@dataclass(frozen=True)
class ChainResult:
    """Outcome of executing the router and specialist chain for one turn."""

    route: AgentRoute
    reply: str
    verdict: Verdict | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    error: str | None = None


def _llm_unavailable_fallback() -> ChainResult:
    return ChainResult(
        route=AgentRoute.FALLBACK,
        reply=LLM_UNAVAILABLE_REPLY,
        error=LLM_UNAVAILABLE_ERROR,
    )


def _build_deterministic_analyze_reply(verdict: Verdict) -> str:
    """Build a Spanish summary from the classifier verdict when the LLM is unavailable."""
    probability_pct = f"{verdict.spam_probability * 100:.1f}%"
    tokens = (
        ", ".join(verdict.detected_tokens) if verdict.detected_tokens else "ninguno"
    )
    if verdict.label.lower() == "spam":
        recommendation = (
            "Recomendación: no hagas clic en enlaces ni compartas códigos o "
            "datos personales, y bloquea al remitente."
        )
    else:
        recommendation = (
            "Recomendación: aunque el mensaje parece legítimo, verifica siempre "
            "al remitente antes de compartir información sensible."
        )
    return (
        f"Resultado del clasificador: {verdict.label} (nivel de riesgo {verdict.risk_level}, "
        f"probabilidad de spam {probability_pct}). "
        f"Tokens detectados: {tokens}. {recommendation}"
    )


def execute_chain(
    llm: LLMClient,
    tool_runner: ToolRunner,
    user_message: str,
    history: Sequence[HistoryTurn] | None = None,
) -> ChainResult:
    """Run intent classification -> optional tool execution -> specialist reply."""
    router = IntentRouter(llm)
    try:
        decision = router.route(user_message, history)
    except LLMUnavailableError:
        return _llm_unavailable_fallback()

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
        try:
            reply = llm.complete(messages, json_mode=False)
        except LLMUnavailableError:
            return _llm_unavailable_fallback()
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
    try:
        reply = llm.complete(messages, json_mode=False)
    except LLMUnavailableError:
        return ChainResult(
            route=AgentRoute.ANALYZE,
            reply=_build_deterministic_analyze_reply(verdict),
            verdict=verdict,
            tool_calls=[tool_call],
            error=LLM_UNAVAILABLE_ERROR,
        )
    return ChainResult(
        route=AgentRoute.ANALYZE,
        reply=reply,
        verdict=verdict,
        tool_calls=[tool_call],
    )
