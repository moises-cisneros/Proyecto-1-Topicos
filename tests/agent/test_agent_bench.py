"""Unit and manual real-LLM integration tests for the HU-24 model comparison benchmark."""

import json
from datetime import UTC, datetime

import httpx
import pytest

from agent.bench.compare_models import (
    BENCHMARK_CASES,
    BenchmarkCase,
    ModelBenchmarkResult,
    ModelSpec,
    evaluate_model,
    load_benchmark_models,
    percentile,
    render_comparison_markdown,
    run_benchmark,
    select_default_model,
    write_comparison_report,
)
from agent.llm_client import LLMClientError
from agent.ports import LLMClient
from agent.schemas import AgentRoute

BENCH_ENV = {
    "BENCH_REMOTE_MODELS": "remote-a, remote-b",
    "BENCH_LOCAL_MODELS": "local-a,local-b",
}
BENCHMARK_MODELS = load_benchmark_models(BENCH_ENV)


class _ScriptedRouterClient:
    """Simulated LLMClient returning per-prompt scripted responses."""

    def __init__(self, responder):
        self._responder = responder
        self.calls: list[dict] = []

    def complete(self, messages: list[dict[str, str]], json_mode: bool) -> str:
        self.calls.append({"messages": messages, "json_mode": json_mode})
        return self._responder(messages, len(self.calls))


def _valid_json_for_case(case: BenchmarkCase) -> str:
    if case.expected_route == AgentRoute.ANALYZE:
        return json.dumps({"route": "analyze", "sms_text": case.user_message})
    return json.dumps({"route": case.expected_route.value, "sms_text": None})


def _local_probe_transport(
    model_ids: tuple[str, ...] = ("local-a",),
) -> httpx.MockTransport:
    """Simulates GET /models on the local server listing the given models."""

    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url).endswith("/models")
        return httpx.Response(200, json={"data": [{"id": m} for m in model_ids]})

    return httpx.MockTransport(handler)


def _router_llm_transport(
    seen_payloads: list[dict] | None = None,
) -> httpx.MockTransport:
    """Simulates /chat/completions answering every benchmark case with its expected route."""

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        if seen_payloads is not None:
            seen_payloads.append(body)
        user_msg = body["messages"][-1]["content"]
        matched = next(c for c in BENCHMARK_CASES if c.user_message == user_msg)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": _valid_json_for_case(matched),
                        }
                    }
                ]
            },
        )

    return httpx.MockTransport(handler)


def test_default_report_does_not_overwrite_the_curated_comparison():
    from agent.bench.compare_models import DEFAULT_OUTPUT_PATH

    assert DEFAULT_OUTPUT_PATH.as_posix() == "docs/evidence/llm_benchmark_latest.md"


def test_benchmark_dataset_and_models_contract():
    assert len(BENCHMARK_CASES) == 20
    routes = {c.expected_route for c in BENCHMARK_CASES}
    assert routes == {
        AgentRoute.ANALYZE,
        AgentRoute.QUESTION,
        AgentRoute.MISSING_INFO,
        AgentRoute.OUT_OF_SCOPE,
    }
    assert [(m.provider, m.model_id) for m in BENCHMARK_MODELS] == [
        ("remote", "remote-a"),
        ("remote", "remote-b"),
        ("local", "local-a"),
        ("local", "local-b"),
    ]


def test_load_benchmark_models_is_empty_without_env():
    assert load_benchmark_models({}) == ()


def test_percentile_calculation():
    values = [10.0, 20.0, 30.0, 40.0, 50.0]
    assert percentile(values, 50.0) == pytest.approx(30.0)
    assert percentile(values, 95.0) == pytest.approx(48.0)
    assert percentile([42.0], 95.0) == pytest.approx(42.0)


def test_evaluate_model_perfect_responses():
    spec = BENCHMARK_MODELS[2]
    expected_by_msg = {c.user_message: _valid_json_for_case(c) for c in BENCHMARK_CASES}

    def factory(_spec: ModelSpec) -> LLMClient:
        return _ScriptedRouterClient(
            lambda msgs, _n: expected_by_msg[msgs[-1]["content"]]
        )

    result = evaluate_model(spec, factory)
    assert result.status == "measured"
    assert result.total_cases == 20
    assert result.route_accuracy == pytest.approx(1.0)
    assert result.first_try_json_rate == pytest.approx(1.0)
    assert result.latency_p50_ms is not None and result.latency_p50_ms >= 0.0
    assert (
        result.latency_p95_ms is not None
        and result.latency_p95_ms >= result.latency_p50_ms
    )


def test_evaluate_model_handles_retry_wrong_route_and_errors():
    spec = BENCHMARK_MODELS[0]
    cases = [
        BenchmarkCase("c1", "msg 1", AgentRoute.QUESTION),
        BenchmarkCase("c2", "msg 2", AgentRoute.OUT_OF_SCOPE),
        BenchmarkCase("c3", "msg 3", AgentRoute.MISSING_INFO),
        BenchmarkCase("c4", "msg 4", AgentRoute.ANALYZE),
    ]

    def factory(_spec: ModelSpec) -> LLMClient:
        def responder(msgs, call_num: int) -> str:
            user_msg = msgs[1]["content"]
            if user_msg == "msg 1":
                # Valid JSON on first try, correct route
                return '{"route": "question", "sms_text": null}'
            if user_msg == "msg 2":
                # Invalid JSON on first try, valid + correct on retry
                if call_num == 1:
                    return "not-json"
                return '{"route": "out_of_scope", "sms_text": null}'
            if user_msg == "msg 3":
                # Valid JSON on first try, WRONG route
                return '{"route": "question", "sms_text": null}'
            raise LLMClientError("timeout")

        return _ScriptedRouterClient(responder)

    result = evaluate_model(spec, factory, cases=cases)
    assert result.status == "measured"
    assert result.total_cases == 4
    # c1 and c2 are route_correct -> 2/4 = 0.5
    assert result.route_accuracy == pytest.approx(0.5)
    # c1 and c3 had valid JSON on first try -> 2/4 = 0.5
    assert result.first_try_json_rate == pytest.approx(0.5)
    assert result.cases[3].error == "timeout"


def test_select_default_model_prefers_accuracy_then_p95_latency():
    m1, m2, m3, m4 = BENCHMARK_MODELS
    results = [
        ModelBenchmarkResult(
            spec=m1,
            status="measured",
            total_cases=20,
            route_accuracy=0.90,
            first_try_json_rate=1.0,
            latency_p50_ms=100.0,
            latency_p95_ms=250.0,
        ),
        ModelBenchmarkResult(
            spec=m2,
            status="measured",
            total_cases=20,
            route_accuracy=0.95,
            first_try_json_rate=0.95,
            latency_p50_ms=300.0,
            latency_p95_ms=500.0,
        ),
        ModelBenchmarkResult(
            spec=m3,
            status="measured",
            total_cases=20,
            route_accuracy=0.95,
            first_try_json_rate=1.0,
            latency_p50_ms=120.0,
            latency_p95_ms=220.0,
        ),
        ModelBenchmarkResult(
            spec=m4,
            status="not_measured",
            reason="No descargado",
            total_cases=20,
        ),
    ]

    winner = select_default_model(results)
    assert winner is not None
    assert winner.spec == m3  # tied on 0.95 accuracy, lower p95 (220 < 500)


def test_select_default_model_returns_none_when_all_not_measured():
    results = [
        ModelBenchmarkResult(
            spec=m, status="not_measured", reason="No disponible", total_cases=20
        )
        for m in BENCHMARK_MODELS
    ]
    assert select_default_model(results) is None


def test_run_benchmark_marks_unavailable_models_and_never_leaks_secrets(tmp_path):
    def failing_probe(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    results = run_benchmark(
        env={**BENCH_ENV, "BENCH_LOCAL_BASE_URL": "http://local.test/v1"},
        local_probe_transport=httpx.MockTransport(failing_probe),
    )
    assert len(results) == 4
    for res in results:
        assert res.status == "not_measured"
        assert res.reason
        assert res.route_accuracy is None
        assert res.first_try_json_rate is None
        assert res.latency_p50_ms is None
        assert res.latency_p95_ms is None

    out_file = tmp_path / "llm_comparison.md"
    _, winner = write_comparison_report(output_path=out_file, results=results)
    assert winner is None
    text = out_file.read_text(encoding="utf-8")
    assert "no medido" in text
    assert "Ningún modelo estuvo disponible" in text


def test_run_benchmark_partial_local_availability_and_no_secret_in_markdown():
    secret_token = "remote-secret-token-should-never-appear"

    results = run_benchmark(
        env={
            **BENCH_ENV,
            "BENCH_REMOTE_API_KEY": secret_token,
            "BENCH_LOCAL_BASE_URL": "http://local.test/v1",
        },
        local_probe_transport=_local_probe_transport(),
        llm_transport=_router_llm_transport(),
    )

    by_id = {r.spec.model_id: r for r in results}
    assert by_id["remote-a"].status == "not_measured"
    assert "BENCH_REMOTE_BASE_URL" in (by_id["remote-a"].reason or "")
    assert by_id["remote-b"].status == "not_measured"
    assert by_id["local-a"].status == "measured"
    assert by_id["local-a"].route_accuracy == pytest.approx(1.0)
    assert by_id["local-b"].status == "not_measured"
    assert "no disponible" in (by_id["local-b"].reason or "").lower()

    md = render_comparison_markdown(
        results,
        select_default_model(results),
        generated_at=datetime(2026, 12, 6, 8, 0, 0, tzinfo=UTC),
    )
    assert secret_token not in md
    assert "`LLM_MODEL` en `.env`:** `local-a`" in md


def test_run_benchmark_requires_local_base_url_when_local_models_configured():
    results = run_benchmark(env={"BENCH_LOCAL_MODELS": "local-a"})

    assert [r.status for r in results] == ["not_measured"]
    assert "BENCH_LOCAL_BASE_URL" in (results[0].reason or "")


@pytest.mark.real_llm
def test_compare_models_real_llm_manual(tmp_path):
    """Manual integration run against the providers configured in BENCH_* variables."""
    out_file = tmp_path / "llm_comparison_real.md"
    results, _ = write_comparison_report(output_path=out_file)
    assert len(results) == len(load_benchmark_models())
    assert out_file.exists()


@pytest.mark.parametrize(
    ("json_mode_value", "expect_response_format"),
    [(None, True), ("off", False), ("no", False)],
)
def test_run_benchmark_sends_response_format_unless_json_mode_is_off(
    json_mode_value, expect_response_format
):
    seen_payloads: list[dict] = []

    env = {
        "BENCH_LOCAL_MODELS": "local-a",
        "BENCH_LOCAL_BASE_URL": "http://local.test/v1",
    }
    if json_mode_value is not None:
        env["BENCH_JSON_MODE"] = json_mode_value

    results = run_benchmark(
        env=env,
        local_probe_transport=_local_probe_transport(),
        llm_transport=_router_llm_transport(seen_payloads),
    )

    assert results[0].status == "measured"
    assert results[0].route_accuracy == pytest.approx(1.0)
    assert seen_payloads
    assert all(
        ("response_format" in payload) is expect_response_format
        for payload in seen_payloads
    )


@pytest.mark.parametrize(("raw", "expected"), [(None, None), ("false", "none")])
def test_run_benchmark_sends_reasoning_effort_from_env(raw, expected):
    seen_payloads: list[dict] = []

    env = {
        "BENCH_LOCAL_MODELS": "local-a",
        "BENCH_LOCAL_BASE_URL": "http://local.test/v1",
    }
    if raw is not None:
        env["BENCH_REASONING_EFFORT"] = raw

    run_benchmark(
        env=env,
        local_probe_transport=_local_probe_transport(),
        llm_transport=_router_llm_transport(seen_payloads),
    )

    assert seen_payloads
    assert all(payload.get("reasoning_effort") == expected for payload in seen_payloads)


def test_run_benchmark_rejects_unknown_reasoning_effort():
    from agent.config import ConfigError

    with pytest.raises(ConfigError) as exc_info:
        run_benchmark(
            env={
                "BENCH_LOCAL_MODELS": "local-a",
                "BENCH_LOCAL_BASE_URL": "http://local.test/v1",
                "BENCH_REASONING_EFFORT": "hgih",
            },
            local_probe_transport=_local_probe_transport(),
            llm_transport=_router_llm_transport(),
        )

    assert "BENCH_REASONING_EFFORT" in str(exc_info.value)
    assert "'hgih'" in str(exc_info.value)
