"""Unit tests for OpenAI-compatible LLMClient using simulated HTTP transport (no network)."""

import json
import logging

import httpx
import pytest

from agent.config import AgentConfig
from agent.limits import LLM_TIMEOUT_S
from agent.llm_client import LLMClientError, OpenAILLMClient
from agent.ports import LLMClient


def _openai_response(content: str, status_code: int = 200) -> httpx.Response:
    return httpx.Response(
        status_code=status_code,
        json={
            "id": "chatcmpl-test",
            "object": "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": "stop",
                }
            ],
        },
    )


def test_llm_client_satisfies_protocol():
    transport = httpx.MockTransport(lambda req: _openai_response("ok"))
    client = OpenAILLMClient(
        base_url="http://localhost:11434/v1",
        api_key="",
        model="llama3.2:3b",
        transport=transport,
    )
    assert isinstance(client, LLMClient)


def test_llm_client_valid_response_and_payload_contract():
    captured_requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        return _openai_response('{"route": "question"}')

    client = OpenAILLMClient(
        base_url="https://api.example.com/v1/",
        api_key="secret-test-key",
        model="@cf/mistralai/mistral-small-3.1-24b-instruct",
        transport=httpx.MockTransport(handler),
    )

    reply = client.complete(
        messages=[{"role": "user", "content": "Hola"}],
        json_mode=True,
    )

    assert reply == '{"route": "question"}'
    assert len(captured_requests) == 1
    req = captured_requests[0]
    assert str(req.url) == "https://api.example.com/v1/chat/completions"
    assert req.headers["Authorization"] == "Bearer secret-test-key"
    body = json.loads(req.content.decode("utf-8"))
    assert body["model"] == "@cf/mistralai/mistral-small-3.1-24b-instruct"
    assert body["temperature"] == 0
    assert body["response_format"] == {"type": "json_object"}
    assert client.timeout_s == LLM_TIMEOUT_S


def test_llm_client_retries_once_on_invalid_json_in_json_mode():
    attempts = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return _openai_response("not valid json {{{")
        return _openai_response('{"route": "analyze"}')

    client = OpenAILLMClient(
        base_url="http://localhost:11434/v1",
        api_key="",
        model="llama3.2:3b",
        transport=httpx.MockTransport(handler),
    )

    reply = client.complete(messages=[{"role": "user", "content": "Analiza esto"}], json_mode=True)
    assert reply == '{"route": "analyze"}'
    assert attempts == 2


def test_llm_client_raises_after_single_retry_on_persistent_invalid_json():
    attempts = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return _openai_response("still not json")

    client = OpenAILLMClient(
        base_url="http://localhost:11434/v1",
        api_key="",
        model="llama3.2:3b",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(LLMClientError):
        client.complete(messages=[{"role": "user", "content": "Analiza"}], json_mode=True)
    assert attempts == 2


def test_llm_client_raises_on_timeout():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    client = OpenAILLMClient(
        base_url="http://localhost:11434/v1",
        api_key="super-secret-key",
        model="llama3.2:3b",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(LLMClientError) as exc_info:
        client.complete(messages=[{"role": "user", "content": "Hola"}], json_mode=False)
    assert "super-secret-key" not in str(exc_info.value)


def test_llm_client_raises_on_http_5xx_without_leaking_key(caplog):
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=502, json={"error": "bad gateway"})

    client = OpenAILLMClient(
        base_url="https://api.example.com/v1",
        api_key="super-secret-key",
        model="llama3.2:3b",
        transport=httpx.MockTransport(handler),
    )

    with caplog.at_level(logging.DEBUG):
        with pytest.raises(LLMClientError) as exc_info:
            client.complete(messages=[{"role": "user", "content": "Hola"}], json_mode=False)

    assert "super-secret-key" not in str(exc_info.value)
    assert "super-secret-key" not in repr(client)
    assert "super-secret-key" not in caplog.text


def test_config_defaults_and_secret_safety(monkeypatch):
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("PREDICT_BASE_URL", raising=False)

    cfg = AgentConfig.from_env()
    assert cfg.llm_base_url == "http://localhost:11434/v1"
    assert cfg.llm_model == "llama3.2:3b"
    assert cfg.predict_base_url == "http://api:8000"

    monkeypatch.setenv("LLM_BASE_URL", "https://api.cloudflare.com/client/v4/accounts/acc/ai/v1")
    monkeypatch.setenv("LLM_API_KEY", "cf-secret-token")
    monkeypatch.delenv("LLM_MODEL", raising=False)

    cf_cfg = AgentConfig.from_env()
    assert cf_cfg.llm_model == "@cf/mistralai/mistral-small-3.1-24b-instruct"
    assert "cf-secret-token" not in repr(cf_cfg)
