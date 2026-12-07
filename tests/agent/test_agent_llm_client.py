"""Unit tests for OpenAI-compatible LLMClient using simulated HTTP transport (no network)."""

import json
import logging
import os

import httpx
import pytest

from agent.config import AgentConfig, ConfigError, load_dotenv_file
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
        model="test-model",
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
        model="test-remote-model",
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
    assert body["model"] == "test-remote-model"
    assert body["temperature"] == 0
    assert body["response_format"] == {"type": "json_object"}
    assert client.timeout_s == LLM_TIMEOUT_S


def test_llm_client_omits_response_format_when_json_mode_disabled():
    captured_requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        return _openai_response('{"route": "question"}')

    client = OpenAILLMClient(
        base_url="http://localhost:1234/v1",
        api_key="",
        model="qwen3-4b-toolcalling-codex",
        json_mode_enabled=False,
        transport=httpx.MockTransport(handler),
    )

    reply = client.complete(
        messages=[{"role": "user", "content": "Hola"}], json_mode=True
    )

    assert reply == '{"route": "question"}'
    body = json.loads(captured_requests[0].content.decode("utf-8"))
    assert "response_format" not in body


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("", True),
        ("on", True),
        ("off", False),
        ("false", False),
        ("0", False),
        ("no", False),
        ("NONE", False),
    ],
)
def test_config_llm_json_mode_from_env(monkeypatch, raw, expected):
    monkeypatch.setenv("LLM_BASE_URL", "http://llm.example/v1")
    monkeypatch.setenv("LLM_MODEL", "env-model")
    monkeypatch.setenv("PREDICT_BASE_URL", "http://predict.example")
    monkeypatch.setenv("LLM_JSON_MODE", raw)
    assert AgentConfig.from_env().llm_json_mode is expected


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
        model="test-model",
        transport=httpx.MockTransport(handler),
    )

    reply = client.complete(
        messages=[{"role": "user", "content": "Analiza esto"}], json_mode=True
    )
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
        model="test-model",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(LLMClientError):
        client.complete(
            messages=[{"role": "user", "content": "Analiza"}], json_mode=True
        )
    assert attempts == 2


def test_llm_client_raises_on_timeout():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    client = OpenAILLMClient(
        base_url="http://localhost:11434/v1",
        api_key="super-secret-key",
        model="test-model",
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
        model="test-model",
        transport=httpx.MockTransport(handler),
    )

    with caplog.at_level(logging.DEBUG), pytest.raises(LLMClientError) as exc_info:
        client.complete(messages=[{"role": "user", "content": "Hola"}], json_mode=False)

    assert "super-secret-key" not in str(exc_info.value)
    assert "super-secret-key" not in repr(client)
    assert "super-secret-key" not in caplog.text


def test_config_requires_service_urls_from_env(monkeypatch):
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    monkeypatch.delenv("PREDICT_BASE_URL", raising=False)

    with pytest.raises(ConfigError) as exc_info:
        AgentConfig.from_env()

    assert "LLM_BASE_URL" in str(exc_info.value)
    assert "PREDICT_BASE_URL" in str(exc_info.value)


def test_load_dotenv_file_does_not_override_existing_env(monkeypatch, tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# comment\nLLM_BASE_URL=http://from-file/v1\nLLM_MODEL='file-model'\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("LLM_BASE_URL", "http://from-env/v1")
    monkeypatch.delenv("LLM_MODEL", raising=False)

    load_dotenv_file(env_file)

    assert os.environ["LLM_BASE_URL"] == "http://from-env/v1"
    assert os.environ["LLM_MODEL"] == "file-model"
    monkeypatch.delenv("LLM_MODEL", raising=False)


def test_config_reads_values_and_hides_secret(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://llm.example/v1")
    monkeypatch.setenv("LLM_MODEL", "env-model")
    monkeypatch.setenv("PREDICT_BASE_URL", "http://predict.example")
    monkeypatch.setenv("LLM_API_KEY", "secret-token")

    cfg = AgentConfig.from_env()

    assert cfg.llm_base_url == "http://llm.example/v1"
    assert cfg.llm_model == "env-model"
    assert cfg.predict_base_url == "http://predict.example"
    assert "secret-token" not in repr(cfg)


def test_config_requires_model_from_env(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://llm.example/v1")
    monkeypatch.setenv("PREDICT_BASE_URL", "http://predict.example")
    monkeypatch.delenv("LLM_MODEL", raising=False)

    with pytest.raises(ConfigError) as exc_info:
        AgentConfig.from_env()

    assert "LLM_MODEL" in str(exc_info.value)


def test_load_dotenv_file_ignores_keys_outside_allowlist(monkeypatch, tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "LLM_MODEL=file-model\nUNRELATED_SECRET=leak\n", encoding="utf-8"
    )
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("UNRELATED_SECRET", raising=False)

    load_dotenv_file(env_file)

    assert os.environ["LLM_MODEL"] == "file-model"
    assert "UNRELATED_SECRET" not in os.environ
    monkeypatch.delenv("LLM_MODEL", raising=False)


def test_llm_client_accepts_json_wrapped_in_code_fences_without_retry():
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return _openai_response('```json\n{"route": "question"}\n```')

    client = OpenAILLMClient(
        base_url="http://localhost:1234/v1",
        api_key="",
        model="test-model",
        transport=httpx.MockTransport(handler),
    )

    content = client.complete([{"role": "user", "content": "hola"}], json_mode=True)

    assert calls == 1
    assert json.loads(content) == {"route": "question"}


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("", None),
        ("false", "none"),
        ("off", "none"),
        ("0", "none"),
        ("None", "none"),
        ("no", "none"),
        ("low", "low"),
        ("High", "high"),
    ],
)
def test_config_llm_reasoning_effort_from_env(monkeypatch, raw, expected):
    monkeypatch.setenv("LLM_BASE_URL", "http://llm.example/v1")
    monkeypatch.setenv("LLM_MODEL", "env-model")
    monkeypatch.setenv("PREDICT_BASE_URL", "http://predict.example")
    monkeypatch.setenv("LLM_REASONING_EFFORT", raw)
    assert AgentConfig.from_env().llm_reasoning_effort == expected


def test_config_rejects_unknown_reasoning_effort(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://llm.example/v1")
    monkeypatch.setenv("LLM_MODEL", "env-model")
    monkeypatch.setenv("PREDICT_BASE_URL", "http://predict.example")
    monkeypatch.setenv("LLM_REASONING_EFFORT", "hgih")

    with pytest.raises(ConfigError) as exc_info:
        AgentConfig.from_env()

    message = str(exc_info.value)
    assert "LLM_REASONING_EFFORT" in message
    assert "'hgih'" in message
    assert "low, medium, high" in message


@pytest.mark.parametrize("reasoning_effort", [None, "none"])
def test_llm_client_sends_reasoning_effort_only_when_configured(reasoning_effort):
    payloads: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payloads.append(json.loads(request.content.decode("utf-8")))
        return _openai_response("ok")

    client = OpenAILLMClient(
        base_url="http://localhost:1234/v1",
        api_key="",
        model="test-model",
        transport=httpx.MockTransport(handler),
        reasoning_effort=reasoning_effort,
    )
    client.complete([{"role": "user", "content": "hola"}], json_mode=False)

    if reasoning_effort is None:
        assert "reasoning_effort" not in payloads[0]
    else:
        assert payloads[0]["reasoning_effort"] == reasoning_effort
