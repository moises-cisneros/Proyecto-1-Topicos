"""Prompt for the SMS security and smishing Q&A specialist."""

from collections.abc import Sequence

from agent.prompts import history_to_messages
from agent.schemas import HistoryTurn

QUESTION_SYSTEM_PROMPT = """Eres el especialista en preguntas sobre smishing, spam en SMS y funcionamiento de SMS Sentinel.
Responde en español claro, preciso y directo.
Si el usuario quiere analizar un SMS concreto, indícale que puede pegar el texto del mensaje directamente.
No inventes resultados de clasificación ni afirmes haber ejecutado herramientas."""


def build_question_messages(
    user_message: str,
    history: Sequence[HistoryTurn] | None = None,
) -> list[dict[str, str]]:
    """Build messages for the Q&A specialist."""
    messages: list[dict[str, str]] = [
        {"role": "system", "content": QUESTION_SYSTEM_PROMPT}
    ]
    messages.extend(history_to_messages(history))
    messages.append({"role": "user", "content": user_message})
    return messages
