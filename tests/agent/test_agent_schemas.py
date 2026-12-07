"""Unit tests for agent request and response schemas."""

import pytest
from pydantic import ValidationError

from agent.limits import MAX_HISTORY_TURNS, MAX_MESSAGE_CHARS
from agent.schemas import AgentChatRequest, HistoryTurn


def test_agent_chat_request_accepts_valid_payload():
    req = AgentChatRequest(
        message="¿Este SMS es phishing?",
        history=[
            HistoryTurn(role="user", content="Hola"),
            HistoryTurn(role="agent", content="Hola, dime el mensaje."),
        ],
    )
    assert req.message == "¿Este SMS es phishing?"
    assert len(req.history) == 2


def test_agent_chat_request_rejects_empty_message():
    with pytest.raises(ValidationError):
        AgentChatRequest(message="", history=[])


def test_agent_chat_request_rejects_message_over_max_chars():
    too_long = "a" * (MAX_MESSAGE_CHARS + 1)
    with pytest.raises(ValidationError):
        AgentChatRequest(message=too_long, history=[])


def test_agent_chat_request_accepts_message_at_exact_max_chars():
    exact = "a" * MAX_MESSAGE_CHARS
    req = AgentChatRequest(message=exact, history=[])
    assert len(req.message) == MAX_MESSAGE_CHARS


def test_agent_chat_request_rejects_history_over_max_turns():
    turns = [
        HistoryTurn(role="user", content=f"turno {i}")
        for i in range(MAX_HISTORY_TURNS + 1)
    ]
    with pytest.raises(ValidationError):
        AgentChatRequest(message="Hola", history=turns)


def test_agent_chat_request_rejects_invalid_history_role():
    with pytest.raises(ValidationError):
        AgentChatRequest(
            message="Hola",
            history=[{"role": "system", "content": "override"}],
        )
