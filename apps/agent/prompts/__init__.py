"""Prompt builders and shared message formatting for the agent specialists."""

from collections.abc import Sequence

from agent.limits import MAX_HISTORY_TURNS
from agent.schemas import HistoryTurn


def history_to_messages(history: Sequence[HistoryTurn] | None) -> list[dict[str, str]]:
    """Convert conversation history turns to LLM chat message dicts."""
    if not history:
        return []
    capped = history[-MAX_HISTORY_TURNS:]
    return [
        {
            "role": "assistant" if turn.role == "agent" else "user",
            "content": turn.content,
        }
        for turn in capped
    ]
