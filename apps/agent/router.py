"""Intent router for the SMS Sentinel agent."""

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass

from agent.ports import LLMClient
from agent.prompts.router import ROUTER_RETRY_PROMPT, build_router_messages
from agent.schemas import AgentRoute, HistoryTurn

_ALLOWED_ROUTER_ROUTES = {
    AgentRoute.ANALYZE.value,
    AgentRoute.QUESTION.value,
    AgentRoute.MISSING_INFO.value,
    AgentRoute.OUT_OF_SCOPE.value,
}

_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


@dataclass(frozen=True)
class RouterDecision:
    """Validated routing decision produced by the intent router."""

    route: AgentRoute
    sms_text: str | None = None


def _strip_code_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = _FENCE_RE.sub("", text).strip()
    return text


def _parse_router_json(raw: str) -> RouterDecision | None:
    try:
        payload = json.loads(_strip_code_fences(raw))
    except (json.JSONDecodeError, TypeError):
        return None

    if not isinstance(payload, dict):
        return None

    route_value = payload.get("route")
    if not isinstance(route_value, str) or route_value not in _ALLOWED_ROUTER_ROUTES:
        return None

    route = AgentRoute(route_value)
    if route == AgentRoute.ANALYZE:
        sms_text = payload.get("sms_text")
        if not isinstance(sms_text, str) or not sms_text.strip():
            return RouterDecision(route=AgentRoute.MISSING_INFO, sms_text=None)
        return RouterDecision(route=AgentRoute.ANALYZE, sms_text=sms_text.strip())

    return RouterDecision(route=route, sms_text=None)


class IntentRouter:
    """Classifies user intent into an AgentRoute with one JSON-format retry."""

    def __init__(self, llm: LLMClient):
        self._llm = llm

    def route(
        self,
        user_message: str,
        history: Sequence[HistoryTurn] | None = None,
    ) -> RouterDecision:
        """Classify intent and extract SMS text when applicable."""
        messages = build_router_messages(user_message, history)
        raw_response = self._llm.complete(messages, json_mode=True)
        decision = _parse_router_json(raw_response)
        if decision is not None:
            return decision

        retry_messages = [
            *messages,
            {"role": "assistant", "content": raw_response},
            {"role": "user", "content": ROUTER_RETRY_PROMPT},
        ]
        retry_response = self._llm.complete(retry_messages, json_mode=True)
        decision = _parse_router_json(retry_response)
        if decision is not None:
            return decision

        return RouterDecision(route=AgentRoute.FALLBACK, sms_text=None)
