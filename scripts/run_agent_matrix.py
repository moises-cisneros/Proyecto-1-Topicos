#!/usr/bin/env python3
"""Run the 5-case agent evaluation matrix and write evidence to docs/evidence/agent_matrix.json."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
for entry in (ROOT, ROOT / "packages", ROOT / "apps"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from agent.composition import build_default_app  # noqa: E402
from agent.config import AgentConfig  # noqa: E402
from agent.storage.models import AgentBase  # noqa: E402
from agent.storage.repository import DbRunRecorder  # noqa: E402
from agent.tools.registry import ClassifyToolRunner  # noqa: E402
from api.main import app as api_app  # noqa: E402

DEFAULT_OUTPUT = ROOT / "docs" / "evidence" / "agent_matrix.json"

SAMPLE_SPAM_SMS = (
    "URGENTE: Su cuenta bancaria ha sido bloqueada. "
    "Ingrese a http://banco-alerta.com o llame al 900123456"
)
SAMPLE_CASE_5_SMS = "Ganaste un premio en http://bit.ly/123"

MATRIX_CASES: list[dict[str, Any]] = [
    {
        "id": "case_1_analyze_real_model",
        "description": "Solicitud válida con el modelo real",
        "expected_route": "analyze",
        "message": f"Analiza este SMS: {SAMPLE_SPAM_SMS}",
        "simulated_llm_responses": [
            json.dumps({"route": "analyze", "sms_text": SAMPLE_SPAM_SMS}),
            "El clasificador evaluó el SMS como spam de riesgo alto.",
        ],
    },
    {
        "id": "case_2_question",
        "description": "Solicitud con otra ruta (pregunta sobre smishing)",
        "expected_route": "question",
        "message": "¿Qué es el smishing y cómo puedo identificarlo?",
        "simulated_llm_responses": [
            json.dumps({"route": "question", "sms_text": None}),
            "El smishing es una técnica de phishing que utiliza mensajes SMS fraudulentos.",
        ],
    },
    {
        "id": "case_3_missing_info",
        "description": "Solicitud incompleta sin texto SMS",
        "expected_route": "missing_info",
        "message": "Revisa este mensaje por favor",
        "simulated_llm_responses": [
            json.dumps({"route": "missing_info", "sms_text": None}),
        ],
    },
    {
        "id": "case_4_out_of_scope",
        "description": "Solicitud fuera de alcance",
        "expected_route": "out_of_scope",
        "message": "¿Cuál es la capital de Francia?",
        "simulated_llm_responses": [
            json.dumps({"route": "out_of_scope", "sms_text": None}),
        ],
    },
    {
        "id": "case_5_predict_failure",
        "description": "Fallo del servicio de predicción",
        "expected_route": "tool_error",
        "message": f"Analiza este SMS: {SAMPLE_CASE_5_SMS}",
        "simulated_llm_responses": [
            json.dumps({"route": "analyze", "sms_text": SAMPLE_CASE_5_SMS}),
            "ESTE MENSAJE NO DEBE USARSE",
        ],
    },
]


class _ScriptedLLM:
    """Minimal scripted LLM double for deterministic in-process matrix runs."""

    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self._index = 0

    def complete(self, messages: list[dict[str, str]], json_mode: bool) -> str:
        del messages, json_mode
        idx = min(self._index, len(self._responses) - 1)
        self._index += 1
        return self._responses[idx]


def _format_case_result(
    case: dict[str, Any], payload: dict[str, Any], elapsed_ms: int
) -> dict[str, Any]:
    route = payload.get("route")
    verdict = payload.get("verdict")
    tool_calls = payload.get("tool_calls", [])
    passed = route == case["expected_route"]
    if case["expected_route"] == "analyze":
        passed = passed and verdict is not None and len(tool_calls) == 1
    elif case["expected_route"] == "tool_error":
        passed = (
            passed
            and verdict is None
            and len(tool_calls) == 1
            and tool_calls[0].get("status") != "ok"
        )
    else:
        passed = passed and verdict is None and len(tool_calls) == 0

    return {
        "id": case["id"],
        "description": case["description"],
        "expected_route": case["expected_route"],
        "input": {
            "message": case["message"],
            "history": [],
        },
        "route": route,
        "tools": tool_calls,
        "output": {
            "reply": payload.get("reply"),
            "verdict": verdict,
            "run_id": payload.get("run_id"),
            "model": payload.get("model"),
        },
        "latency_ms": payload.get("latency_ms", elapsed_ms),
        "passed": passed,
    }


def run_inprocess_matrix() -> dict[str, Any]:
    """Execute all 5 cases against real in-memory API/.joblib/DB and scripted LLM."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    AgentBase.metadata.create_all(bind=engine)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    recorder = DbRunRecorder(session_factory=session_factory)
    config = AgentConfig(
        llm_base_url="http://inprocess-llm.invalid/v1",
        llm_api_key="",
        llm_model="simulated-llm",
        predict_base_url="http://inprocess-api:8000",
    )

    def _failing_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    results: list[dict[str, Any]] = []
    try:
        with TestClient(api_app) as api_client:
            stopped_client = httpx.Client(
                base_url="http://stopped-api:8000",
                transport=httpx.MockTransport(_failing_handler),
            )
            try:
                for case in MATRIX_CASES:
                    is_failure_case = case["expected_route"] == "tool_error"
                    runner = ClassifyToolRunner(
                        client=stopped_client if is_failure_case else api_client
                    )
                    agent_app = build_default_app(
                        config=config,
                        llm_client=_ScriptedLLM(case["simulated_llm_responses"]),
                        tool_runner=runner,
                        run_recorder=recorder,
                        predict_health_checker=lambda up=not is_failure_case: up,
                    )
                    agent_client = TestClient(agent_app)
                    t0 = time.perf_counter()
                    resp = agent_client.post(
                        "/agent/chat",
                        json={"message": case["message"], "history": []},
                    )
                    resp.raise_for_status()
                    elapsed_ms = int((time.perf_counter() - t0) * 1000)
                    results.append(_format_case_result(case, resp.json(), elapsed_ms))
            finally:
                stopped_client.close()
    finally:
        AgentBase.metadata.drop_all(bind=engine)
        engine.dispose()

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "mode": "inprocess",
        "agent_url": "inprocess://agent.main:app",
        "all_passed": all(item["passed"] for item in results),
        "cases": results,
    }


def run_live_matrix(
    agent_url: str,
    stop_predict_cmd: str | None = None,
    start_predict_cmd: str | None = None,
    timeout_s: float = 30.0,
) -> dict[str, Any]:
    """Execute all 5 cases against a running agent HTTP service."""
    results: list[dict[str, Any]] = []
    with httpx.Client(base_url=agent_url.rstrip("/"), timeout=timeout_s) as client:
        for case in MATRIX_CASES:
            is_failure_case = case["expected_route"] == "tool_error"
            if is_failure_case and stop_predict_cmd:
                subprocess.run(stop_predict_cmd, shell=True, check=True)
            try:
                t0 = time.perf_counter()
                resp = client.post(
                    "/agent/chat",
                    json={"message": case["message"], "history": []},
                )
                resp.raise_for_status()
                elapsed_ms = int((time.perf_counter() - t0) * 1000)
                results.append(_format_case_result(case, resp.json(), elapsed_ms))
            finally:
                if is_failure_case and start_predict_cmd:
                    subprocess.run(start_predict_cmd, shell=True, check=True)

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "mode": "live",
        "agent_url": agent_url,
        "all_passed": all(item["passed"] for item in results),
        "cases": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run the 5-case SMS Sentinel agent matrix."
    )
    parser.add_argument(
        "--mode",
        choices=("live", "inprocess"),
        default="inprocess",
        help="Run against a live agent service or in-process with real API/.joblib/DB.",
    )
    parser.add_argument(
        "--agent-url",
        default=os.getenv("AGENT_BASE_URL"),
        help="Base URL of the agent service (defaults to the AGENT_BASE_URL environment variable).",
    )
    parser.add_argument(
        "--stop-predict-cmd",
        default=None,
        help="Command to stop predict service for case 5.",
    )
    parser.add_argument(
        "--start-predict-cmd",
        default=None,
        help="Command to restart predict service after case 5.",
    )
    parser.add_argument(
        "--output", type=Path, default=DEFAULT_OUTPUT, help="Output JSON evidence path."
    )
    args = parser.parse_args()

    if args.mode == "live":
        if not args.agent_url:
            parser.error(
                "--agent-url or the AGENT_BASE_URL environment variable is required in live mode."
            )
        evidence = run_live_matrix(
            agent_url=args.agent_url,
            stop_predict_cmd=args.stop_predict_cmd,
            start_predict_cmd=args.start_predict_cmd,
        )
    else:
        evidence = run_inprocess_matrix()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"[ok] Wrote {len(evidence['cases'])} cases to {args.output} (all_passed={evidence['all_passed']})"
    )
    return 0 if evidence["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
