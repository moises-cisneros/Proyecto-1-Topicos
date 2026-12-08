"""Offline tests for scripts/run_exam.py report routing and threshold gating."""

from __future__ import annotations

import json

import pytest

from scripts import run_exam

FAILING_MODEL = {
    "total": 2,
    "evaluated": 2,
    "errors": 0,
    "accuracy": 0.5,
    "f1_spam": 0.1,
    "failures": [],
}
PERFECT_AGENT = {
    "total": 1,
    "evaluated": 1,
    "errors": 0,
    "route_accuracy": 1.0,
    "label_accuracy": 1.0,
    "failures": [],
}


@pytest.fixture
def offline_exam(monkeypatch, tmp_path):
    """Replace the HTTP evaluators and run from an empty working directory."""
    monkeypatch.setattr(run_exam, "_evaluate_model", lambda *a, **k: FAILING_MODEL)
    monkeypatch.setattr(run_exam, "_evaluate_agent", lambda *a, **k: PERFECT_AGENT)
    monkeypatch.setattr(run_exam, "_render_markdown", lambda report: "report" + chr(10))
    monkeypatch.setattr(run_exam, "_agent_model", lambda *a, **k: "fake-llm")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_without_output_dir_no_report_is_written(offline_exam):
    exit_code = run_exam.main(["--subset", "exam"])

    assert exit_code == 1
    assert list(offline_exam.iterdir()) == []


def test_demo_subset_writes_its_own_report_and_does_not_gate(offline_exam):
    out = offline_exam / "out"

    exit_code = run_exam.main(["--subset", "demo", "--output-dir", str(out)])

    assert exit_code == 0
    assert sorted(p.name for p in out.iterdir()) == [
        "exam_report_demo.json",
        "exam_report_demo.md",
    ]
    report = json.loads((out / "exam_report_demo.json").read_text(encoding="utf-8"))
    assert report["subset"] == "demo"
    assert report["passed"] is False
    assert report["thresholds_enforced"] is False


@pytest.mark.parametrize("subset", ["exam", "all"])
def test_exam_and_all_subsets_gate_and_write_the_report(offline_exam, subset):
    out = offline_exam / "out"

    exit_code = run_exam.main(["--subset", subset, "--output-dir", str(out)])

    assert exit_code == 1
    assert sorted(p.name for p in out.iterdir()) == [
        "exam_report.json",
        "exam_report.md",
    ]
    report = json.loads((out / "exam_report.json").read_text(encoding="utf-8"))
    assert report["subset"] == subset
    assert report["thresholds_enforced"] is True
    assert report["agent_model"] == "fake-llm"


def _fake_post(responses):
    """Return a _post_json stand-in that answers each URL call from a queue."""
    queue = list(responses)

    def fake(url, payload, timeout_s):
        return queue.pop(0)

    return fake


MODEL_ROWS = [
    {
        "id": "m1",
        "text": "a",
        "label": "spam",
        "category": "c",
        "difficulty": "easy",
        "reserved": "exam",
    },
    {
        "id": "m2",
        "text": "b",
        "label": "ham",
        "category": "c",
        "difficulty": "easy",
        "reserved": "exam",
    },
    {
        "id": "m3",
        "text": "c",
        "label": "ham",
        "category": "c",
        "difficulty": "easy",
        "reserved": "exam",
    },
    {
        "id": "m4",
        "text": "d",
        "label": "spam",
        "category": "c",
        "difficulty": "easy",
        "reserved": "exam",
    },
]


def test_model_metrics_exclude_transport_errors(monkeypatch):
    monkeypatch.setattr(
        run_exam,
        "_post_json",
        _fake_post(
            [
                (200, {"label": "spam"}, 1.0, None),  # TP
                (200, {"label": "spam"}, 1.0, None),  # FP
                (0, None, 1.0, "connection refused"),  # error on a ham row
                (500, None, 1.0, "HTTP 500"),  # error on a spam row
            ]
        ),
    )

    result = run_exam._evaluate_model("http://api", MODEL_ROWS, timeout_s=1)

    assert result["errors"] == 2
    assert result["evaluated"] == 2
    assert result["confusion_matrix"] == {"tp": 1, "fp": 1, "tn": 0, "fn": 0}
    assert result["accuracy"] == 0.5
    assert result["precision_spam"] == 0.5
    assert result["recall_spam"] == 1.0
    assert len(result["failures"]) == 3


def test_agent_metrics_exclude_transport_errors(monkeypatch):
    cases = [
        {
            "id": "a1",
            "prompt": "x",
            "expected_route": "question",
            "expected_label": None,
            "reserved": "exam",
        },
        {
            "id": "a2",
            "prompt": "y",
            "expected_route": "analyze",
            "expected_label": "spam",
            "reserved": "exam",
        },
    ]
    monkeypatch.setattr(
        run_exam,
        "_post_json",
        _fake_post(
            [
                (200, {"route": "question", "verdict": None}, 1.0, None),
                (0, None, 1.0, "timed out"),
            ]
        ),
    )

    result = run_exam._evaluate_agent("http://agent", cases, timeout_s=1)

    assert result["errors"] == 1
    assert result["evaluated"] == 1
    assert result["route_accuracy"] == 1.0
    assert len(result["failures"]) == 1


@pytest.mark.parametrize("subset", ["demo", "exam"])
def test_transport_errors_make_the_run_incomplete(offline_exam, monkeypatch, subset):
    errored = dict(FAILING_MODEL, f1_spam=1.0, errors=1, evaluated=1)
    monkeypatch.setattr(run_exam, "_evaluate_model", lambda *a, **k: errored)
    out = offline_exam / "out"

    exit_code = run_exam.main(["--subset", subset, "--output-dir", str(out)])

    assert exit_code == 2
    name = "exam_report_demo.json" if subset == "demo" else "exam_report.json"
    report = json.loads((out / name).read_text(encoding="utf-8"))
    assert report["complete"] is False
    assert report["passed"] is False


def test_agent_llm_outage_counts_as_an_error_not_a_route_miss(monkeypatch):
    cases = [
        {
            "id": "a1",
            "prompt": "x",
            "expected_route": "question",
            "expected_label": None,
            "reserved": "exam",
        },
    ]
    monkeypatch.setattr(
        run_exam,
        "_post_json",
        _fake_post(
            [
                (
                    200,
                    {"route": "fallback", "verdict": None, "error": "llm_unavailable"},
                    1.0,
                    None,
                ),
            ]
        ),
    )

    result = run_exam._evaluate_agent("http://agent", cases, timeout_s=1)

    assert result["errors"] == 1
    assert result["evaluated"] == 0
    assert result["failures"][0]["error"] == "llm_unavailable"


def test_agent_other_error_markers_still_count_as_route_misses(monkeypatch):
    cases = [
        {
            "id": "a1",
            "prompt": "x",
            "expected_route": "question",
            "expected_label": None,
            "reserved": "exam",
        },
    ]
    monkeypatch.setattr(
        run_exam,
        "_post_json",
        _fake_post(
            [
                (
                    200,
                    {
                        "route": "fallback",
                        "verdict": None,
                        "error": "invalid_router_json",
                    },
                    1.0,
                    None,
                ),
            ]
        ),
    )

    result = run_exam._evaluate_agent("http://agent", cases, timeout_s=1)

    assert result["errors"] == 0
    assert result["evaluated"] == 1
    assert result["route_accuracy"] == 0.0
    assert len(result["failures"]) == 1
    failure = result["failures"][0]
    assert failure["actual_route"] == "fallback"
    assert failure["expected_route"] == "question"
    assert failure["error"] is None


def test_exam_marker_matches_the_agent_marker():
    from agent.chain import LLM_UNAVAILABLE_ERROR

    assert run_exam.LLM_UNAVAILABLE_ERROR == LLM_UNAVAILABLE_ERROR


def test_latency_percentiles_exclude_errored_requests(monkeypatch):
    monkeypatch.setattr(
        run_exam,
        "_post_json",
        _fake_post(
            [
                (200, {"label": "spam"}, 10.0, None),
                (200, {"label": "ham"}, 10.0, None),
                (0, None, 5000.0, "timed out"),
                (500, None, 9000.0, "HTTP 500"),
            ]
        ),
    )
    model = run_exam._evaluate_model("http://api", MODEL_ROWS, timeout_s=1)
    assert model["latency_ms"] == {"p50": 10.0, "p95": 10.0}

    cases = [
        {"id": "a1", "prompt": "x", "expected_route": "question", "reserved": "exam"},
        {"id": "a2", "prompt": "y", "expected_route": "question", "reserved": "exam"},
    ]
    monkeypatch.setattr(
        run_exam,
        "_post_json",
        _fake_post(
            [
                (200, {"route": "question", "verdict": None}, 20.0, None),
                (0, None, 8000.0, "timed out"),
            ]
        ),
    )
    agent = run_exam._evaluate_agent("http://agent", cases, timeout_s=1)
    assert agent["latency_ms"] == {"p50": 20.0, "p95": 20.0}


class _FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_post_json_latency_includes_reading_the_body(monkeypatch):
    clock = _FakeClock()

    class _Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            clock.now += 0.5  # the body takes 500 ms to arrive
            return b'{"label": "spam"}'

    monkeypatch.setattr(run_exam.time, "perf_counter", clock)
    monkeypatch.setattr(run_exam.urllib.request, "urlopen", lambda *a, **k: _Response())

    status, body, elapsed_ms, err = run_exam._post_json("http://api", {}, timeout_s=1)

    assert (status, body, err) == (200, {"label": "spam"}, None)
    assert elapsed_ms == 500.0


def test_post_json_survives_an_unreadable_http_error_body(monkeypatch):
    class _BrokenBody:
        def read(self, *args):
            raise ConnectionResetError("reset while reading the error body")

        def close(self):
            pass

    def _raise(*args, **kwargs):
        raise run_exam.urllib.error.HTTPError(
            "http://api", 503, "Service Unavailable", {}, _BrokenBody()
        )

    monkeypatch.setattr(run_exam.urllib.request, "urlopen", _raise)

    status, body, _, err = run_exam._post_json("http://api", {}, timeout_s=1)

    assert (status, body) == (503, None)
    assert err == "HTTP 503: <body unavailable>"
