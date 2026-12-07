"""Unit tests for the agent classify_message tool and ClassifyToolRunner."""

import inspect
import logging

import httpx
import pytest

from agent.limits import MAX_TOOL_CALLS, TOOL_TIMEOUT_S
from agent.ports import ToolRunner
from agent.schemas import ToolCall, Verdict
from agent.tools.classify import classify_message
from agent.tools.registry import ALLOWED_TOOLS, ClassifyToolRunner

SAMPLE_PREDICT_RESPONSE = {
    "label": "spam",
    "spam_probability": 0.9712,
    "ham_probability": 0.0288,
    "risk_level": "CRÍTICO",
    "latency_ms": 2.5,
    "detected_tokens": ["TOKEN_URL"],
    "text": "Gana un premio en http://premio.com",
}


def make_mock_client(handler) -> httpx.Client:
    """Create an in-memory httpx.Client backed by MockTransport (no network)."""
    return httpx.Client(
        transport=httpx.MockTransport(handler), base_url="http://testserver"
    )


def test_classify_message_success_builds_exact_verdict():
    captured: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(
            {
                "method": request.method,
                "path": request.url.path,
                "body": request.read().decode("utf-8"),
                "timeout": request.extensions.get("timeout"),
            }
        )
        return httpx.Response(200, json=SAMPLE_PREDICT_RESPONSE)

    client = make_mock_client(handler)
    call = classify_message("Gana un premio en http://premio.com", client=client)

    assert isinstance(call, ToolCall)
    assert call.name == "classify_message"
    assert call.status == "ok"
    assert call.arguments == {
        "message_to_analyze": "Gana un premio en http://premio.com"
    }
    assert call.latency_ms >= 0
    assert call.result == Verdict(
        label="spam",
        spam_probability=0.9712,
        ham_probability=0.0288,
        risk_level="CRÍTICO",
        detected_tokens=["TOKEN_URL"],
        text="Gana un premio en http://premio.com",
    )
    assert len(captured) == 1
    assert captured[0]["method"] == "POST"
    assert captured[0]["path"] == "/predict"
    assert captured[0]["timeout"]["read"] == TOOL_TIMEOUT_S


def test_classify_message_timeout_returns_controlled_timeout():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Timed out", request=request)

    client = make_mock_client(handler)
    call = classify_message("hola", client=client)

    assert call.status == "timeout"
    assert call.result is None


@pytest.mark.parametrize(
    "status_code,payload",
    [
        (500, {"detail": "internal error"}),
        (503, {"detail": "model not loaded"}),
        (422, {"detail": "unprocessable"}),
        (200, {"unexpected": "shape"}),
    ],
)
def test_classify_message_http_or_schema_error_returns_controlled_error(
    status_code, payload
):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=payload)

    client = make_mock_client(handler)
    call = classify_message("hola", client=client)

    assert call.status == "error"
    assert call.result is None


def test_classify_message_connection_error_returns_controlled_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    client = make_mock_client(handler)
    call = classify_message("hola", client=client)

    assert call.status == "error"
    assert call.result is None


def test_classify_tool_runner_satisfies_protocol():
    runner = ClassifyToolRunner(
        client=make_mock_client(
            lambda r: httpx.Response(200, json=SAMPLE_PREDICT_RESPONSE)
        )
    )
    assert isinstance(runner, ToolRunner)
    expected = list(inspect.signature(ToolRunner.run).parameters)[1:]
    actual = list(inspect.signature(runner.run).parameters)
    assert actual == expected
    assert frozenset({"classify_message"}) == ALLOWED_TOOLS


def test_runner_rejects_non_whitelisted_tool_and_logs_attempt(caplog):
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json=SAMPLE_PREDICT_RESPONSE)

    runner = ClassifyToolRunner(client=make_mock_client(handler))
    with caplog.at_level(logging.WARNING):
        result = runner.run(
            name="execute_shell",
            arguments={"cmd": "rm -rf /"},
            user_message="Analiza este mensaje",
        )

    assert called is False
    assert result.status == "error"
    assert result.result is None
    assert len(runner.rejected_attempts) == 1
    assert runner.rejected_attempts[0]["name"] == "execute_shell"
    assert any("execute_shell" in rec.message for rec in caplog.records)


@pytest.mark.parametrize(
    "bad_arguments",
    [
        {},
        {"message_to_analyze": ""},
        {"message_to_analyze": "   "},
        {"message_to_analyze": 123},
        {"message_to_analyze": "texto inventado por el LLM"},
        {"message_to_analyze": "GANA UN PREMIO EN HTTP://PREMIO.COM"},
    ],
)
def test_runner_rejects_non_substring_argument_without_calling_api(bad_arguments):
    called = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json=SAMPLE_PREDICT_RESPONSE)

    runner = ClassifyToolRunner(client=make_mock_client(handler))
    result = runner.run(
        name="classify_message",
        arguments=bad_arguments,
        user_message="Por favor analiza: Gana un premio en http://premio.com",
    )

    assert called is False
    assert result.status == "error"
    assert result.result is None


def test_runner_allows_literal_substring_and_enforces_max_two_calls():
    api_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal api_calls
        api_calls += 1
        return httpx.Response(200, json=SAMPLE_PREDICT_RESPONSE)

    runner = ClassifyToolRunner(client=make_mock_client(handler))
    user_msg = "Revisa este SMS: Gana un premio en http://premio.com por favor"
    args = {"message_to_analyze": "Gana un premio en http://premio.com"}

    first = runner.run("classify_message", args, user_msg)
    second = runner.run("classify_message", args, user_msg)
    third = runner.run("classify_message", args, user_msg)

    assert MAX_TOOL_CALLS == 2
    assert first.status == "ok" and first.result is not None
    assert second.status == "ok" and second.result is not None
    assert third.status == "error" and third.result is None
    assert api_calls == 2

    runner.reset()
    after_reset = runner.run("classify_message", args, user_msg)
    assert after_reset.status == "ok"
    assert api_calls == 3


def test_classify_message_returns_error_status_when_predict_url_not_configured(
    monkeypatch,
):
    monkeypatch.delenv("PREDICT_BASE_URL", raising=False)

    result = classify_message("Mensaje de prueba")

    assert result.status == "error"
    assert result.result is None
