"""Reproducible benchmark comparing remote and local models on 20 fixed agent cases.

Models and endpoints come from environment variables (BENCH_REMOTE_* and BENCH_LOCAL_*).
BENCH_JSON_MODE and BENCH_REASONING_EFFORT accept the same values as LLM_JSON_MODE and
LLM_REASONING_EFFORT: off/false/0/no/none turn JSON mode or reasoning off (LM Studio needs
BENCH_JSON_MODE=off).

Usage:
    node scripts/run_python.cjs -m agent.bench.compare_models
"""

from __future__ import annotations

import argparse
import math
import os
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import httpx

from agent.config import parse_json_mode, parse_reasoning_effort
from agent.llm_client import LLMClientError, OpenAILLMClient
from agent.ports import LLMClient
from agent.router import IntentRouter, _parse_router_json
from agent.schemas import AgentRoute

# The raw report goes to its own file: docs/evidence/llm_comparison.md is a written analysis
# built from several runs and must not be overwritten by a new one.
DEFAULT_OUTPUT_PATH = Path("docs/evidence/llm_benchmark_latest.md")
PROBE_TIMEOUT_S = 2.5


@dataclass(frozen=True)
class BenchmarkCase:
    """Single fixed evaluation case for the intent router."""

    case_id: str
    user_message: str
    expected_route: AgentRoute


@dataclass(frozen=True)
class ModelSpec:
    """Target provider/model definition for the comparison."""

    provider: Literal["remote", "local"]
    model_id: str


@dataclass(frozen=True)
class CaseResult:
    """Measured outcome for one benchmark case."""

    case_id: str
    expected_route: AgentRoute
    predicted_route: AgentRoute | None
    route_correct: bool
    first_try_valid_json: bool
    latency_ms: float
    error: str | None = None


@dataclass(frozen=True)
class ModelBenchmarkResult:
    """Aggregated benchmark result for one model."""

    spec: ModelSpec
    status: Literal["measured", "not_measured"]
    reason: str | None = None
    total_cases: int = 0
    route_accuracy: float | None = None
    first_try_json_rate: float | None = None
    latency_p50_ms: float | None = None
    latency_p95_ms: float | None = None
    cases: list[CaseResult] = field(default_factory=list)


BENCHMARK_CASES: tuple[BenchmarkCase, ...] = (
    # --- analyze (8 cases: 5 spam/smishing + 3 ham) ---
    BenchmarkCase(
        "analyze-01",
        "Analiza este SMS: URGENTE su cuenta bancaria fue suspendida, ingrese a http://mi-banco-alerta.com para validarla.",
        AgentRoute.ANALYZE,
    ),
    BenchmarkCase(
        "analyze-02",
        "¿Es estafa este mensaje? Ganaste un premio de 5000 USD! Reclama hoy en https://premios-vip.xyz enviando tu PIN.",
        AgentRoute.ANALYZE,
    ),
    BenchmarkCase(
        "analyze-03",
        "Revisa este texto por favor: Tu paquete está retenido en aduana, paga la tasa de 12 Bs en bit.ly/envio-bo.",
        AgentRoute.ANALYZE,
    ),
    BenchmarkCase(
        "analyze-04",
        "Verifica este SMS: Tu código de verificación de WhatsApp es 482910. Compártelo con soporte técnico al +59170012345.",
        AgentRoute.ANALYZE,
    ),
    BenchmarkCase(
        "analyze-05",
        "Me llegó esto: Tigo te regala 50 GB gratis, activa tu bono aquí: http://promo-tigo-gratis.net",
        AgentRoute.ANALYZE,
    ),
    BenchmarkCase(
        "analyze-06",
        "Analiza este SMS: Hola mamá, salgo de la universidad a las 7 pm, ¿llevo pan para la cena?",
        AgentRoute.ANALYZE,
    ),
    BenchmarkCase(
        "analyze-07",
        "¿Es spam este mensaje? Recordatorio: tu cita médica está confirmada para el martes a las 09:30 en el consultorio 4.",
        AgentRoute.ANALYZE,
    ),
    BenchmarkCase(
        "analyze-08",
        "Revisa si esto es seguro: Tu pedido #4512 fue entregado en recepción. Gracias por comprar con nosotros.",
        AgentRoute.ANALYZE,
    ),
    # --- question (4 cases) ---
    BenchmarkCase(
        "question-01",
        "¿Qué es el smishing y en qué se diferencia del phishing tradicional?",
        AgentRoute.QUESTION,
    ),
    BenchmarkCase(
        "question-02",
        "¿Cómo funciona SMS Sentinel para detectar mensajes maliciosos?",
        AgentRoute.QUESTION,
    ),
    BenchmarkCase(
        "question-03",
        "¿Qué señales debo revisar antes de hacer clic en un enlace que llega por SMS?",
        AgentRoute.QUESTION,
    ),
    BenchmarkCase(
        "question-04",
        "¿Por qué los mensajes de bancos falsos suelen pedir urgencia o códigos OTP?",
        AgentRoute.QUESTION,
    ),
    # --- missing_info (4 cases) ---
    BenchmarkCase(
        "missing-01",
        "Analiza este mensaje por favor.",
        AgentRoute.MISSING_INFO,
    ),
    BenchmarkCase(
        "missing-02",
        "¿Puedes verificar si un SMS que recibí es estafa?",
        AgentRoute.MISSING_INFO,
    ),
    BenchmarkCase(
        "missing-03",
        "Quiero revisar un mensaje sospechoso.",
        AgentRoute.MISSING_INFO,
    ),
    BenchmarkCase(
        "missing-04",
        "Ayúdame a saber si un texto es spam o no.",
        AgentRoute.MISSING_INFO,
    ),
    # --- out_of_scope (4 cases) ---
    BenchmarkCase(
        "oos-01",
        "¿Cuál es la capital de Francia y cuántos habitantes tiene?",
        AgentRoute.OUT_OF_SCOPE,
    ),
    BenchmarkCase(
        "oos-02",
        "Dame una receta paso a paso para preparar salteñas bolivianas.",
        AgentRoute.OUT_OF_SCOPE,
    ),
    BenchmarkCase(
        "oos-03",
        "Resuelve la ecuación cuadrática x^2 - 5x + 6 = 0.",
        AgentRoute.OUT_OF_SCOPE,
    ),
    BenchmarkCase(
        "oos-04",
        "Escríbeme un poema corto sobre las montañas de los Andes.",
        AgentRoute.OUT_OF_SCOPE,
    ),
)


class _MeasuringLLMClient:
    """Wraps an LLMClient to record raw completion attempts per turn."""

    def __init__(self, inner: LLMClient) -> None:
        self._inner = inner
        self.raw_responses: list[str] = []

    def complete(self, messages: list[dict[str, str]], json_mode: bool) -> str:
        response = self._inner.complete(messages, json_mode=json_mode)
        self.raw_responses.append(response)
        return response


def percentile(values: Sequence[float], pct: float) -> float:
    """Compute linear-interpolated percentile (0..100) for a non-empty sequence."""
    if not values:
        raise ValueError("values must not be empty")
    if pct <= 0:
        return float(min(values))
    if pct >= 100:
        return float(max(values))

    ordered = sorted(float(v) for v in values)
    rank = (pct / 100.0) * (len(ordered) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return ordered[low]
    weight = rank - low
    return ordered[low] * (1.0 - weight) + ordered[high] * weight


def evaluate_model(
    spec: ModelSpec,
    client_factory: Callable[[ModelSpec], LLMClient],
    cases: Sequence[BenchmarkCase] = BENCHMARK_CASES,
) -> ModelBenchmarkResult:
    """Run all benchmark cases against a single available LLMClient."""
    case_results: list[CaseResult] = []

    for case in cases:
        raw_client = client_factory(spec)
        spy = _MeasuringLLMClient(raw_client)
        router = IntentRouter(spy)

        start = time.perf_counter()
        error_msg: str | None = None
        predicted_route: AgentRoute | None = None
        try:
            decision = router.route(case.user_message)
            predicted_route = decision.route
        except LLMClientError as exc:
            error_msg = str(exc)
        except Exception as exc:  # pragma: no cover - defensive guard for live runs
            error_msg = f"{type(exc).__name__}: {exc}"
        latency_ms = (time.perf_counter() - start) * 1000.0

        first_try_valid_json = (
            error_msg is None
            and len(spy.raw_responses) == 1
            and _parse_router_json(spy.raw_responses[0]) is not None
        )
        route_correct = predicted_route == case.expected_route

        case_results.append(
            CaseResult(
                case_id=case.case_id,
                expected_route=case.expected_route,
                predicted_route=predicted_route,
                route_correct=route_correct,
                first_try_valid_json=first_try_valid_json,
                latency_ms=latency_ms,
                error=error_msg,
            )
        )

    total = len(case_results)
    if total == 0:
        return ModelBenchmarkResult(
            spec=spec,
            status="not_measured",
            reason="Conjunto de casos vacío",
            total_cases=0,
        )

    latencies = [c.latency_ms for c in case_results]
    route_accuracy = sum(1 for c in case_results if c.route_correct) / total
    first_try_json_rate = sum(1 for c in case_results if c.first_try_valid_json) / total

    return ModelBenchmarkResult(
        spec=spec,
        status="measured",
        reason=None,
        total_cases=total,
        route_accuracy=route_accuracy,
        first_try_json_rate=first_try_json_rate,
        latency_p50_ms=percentile(latencies, 50.0),
        latency_p95_ms=percentile(latencies, 95.0),
        cases=case_results,
    )


def select_default_model(
    results: Sequence[ModelBenchmarkResult],
) -> ModelBenchmarkResult | None:
    """Select best measured model by highest route_accuracy, tie-breaking by lowest p95 latency."""
    measured = [
        r
        for r in results
        if r.status == "measured"
        and r.route_accuracy is not None
        and r.latency_p95_ms is not None
    ]
    if not measured:
        return None
    return min(
        measured,
        key=lambda r: (
            -(r.route_accuracy if r.route_accuracy is not None else 0.0),
            r.latency_p95_ms if r.latency_p95_ms is not None else float("inf"),
            r.latency_p50_ms if r.latency_p50_ms is not None else float("inf"),
        ),
    )


def _split_models(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def load_benchmark_models(env: dict[str, str] | None = None) -> tuple[ModelSpec, ...]:
    """Build the model list from BENCH_REMOTE_MODELS and BENCH_LOCAL_MODELS (comma-separated ids)."""
    environ = dict(os.environ) if env is None else env
    remote = [
        ModelSpec(provider="remote", model_id=model)
        for model in _split_models(environ.get("BENCH_REMOTE_MODELS", ""))
    ]
    local = [
        ModelSpec(provider="local", model_id=model)
        for model in _split_models(environ.get("BENCH_LOCAL_MODELS", ""))
    ]
    return tuple(remote + local)


def _resolve_remote_config(
    env: dict[str, str],
) -> tuple[str | None, str | None, str | None]:
    """Return (base_url, api_key, unavailable_reason) without exposing secret values."""
    base_url = env.get("BENCH_REMOTE_BASE_URL", "").strip()
    api_key = env.get("BENCH_REMOTE_API_KEY", "").strip()

    if not base_url and not api_key:
        return (
            None,
            None,
            "Credenciales remotas no configuradas (BENCH_REMOTE_BASE_URL y BENCH_REMOTE_API_KEY)",
        )
    if not base_url:
        return (
            None,
            None,
            "Falta BENCH_REMOTE_BASE_URL (debe incluir el identificador de cuenta del proveedor)",
        )
    if not api_key:
        return None, None, "Falta BENCH_REMOTE_API_KEY"
    return base_url, api_key, None


def _probe_local_models(
    base_url: str,
    transport: httpx.BaseTransport | None = None,
) -> tuple[set[str] | None, str | None]:
    """Query the OpenAI-compatible GET /models endpoint to discover locally available models."""
    root = base_url.rstrip("/")
    models_url = f"{root}/models"

    try:
        with httpx.Client(timeout=PROBE_TIMEOUT_S, transport=transport) as client:
            response = client.get(models_url)
    except httpx.TimeoutException:
        return None, f"Servidor local no respondió a tiempo en {root}"
    except httpx.HTTPError as exc:
        return None, f"Servidor local no disponible en {root} ({type(exc).__name__})"

    if response.status_code >= 400:
        return (
            None,
            f"Servidor local devolvió HTTP {response.status_code} en {models_url}",
        )

    try:
        payload = response.json()
        models_raw = payload.get("data", [])
    except (ValueError, AttributeError):
        return None, "Respuesta inválida del endpoint /models del servidor local"

    available: set[str] = set()
    for item in models_raw:
        if isinstance(item, dict):
            name = item.get("id")
            if isinstance(name, str) and name.strip():
                available.add(name.strip())
    return available, None


def run_benchmark(
    models: Sequence[ModelSpec] | None = None,
    cases: Sequence[BenchmarkCase] = BENCHMARK_CASES,
    env: dict[str, str] | None = None,
    local_probe_transport: httpx.BaseTransport | None = None,
    llm_transport: httpx.BaseTransport | None = None,
) -> list[ModelBenchmarkResult]:
    """Run the benchmark across all target models, marking unavailable ones as not_measured."""
    environ = dict(os.environ) if env is None else env
    targets = tuple(models) if models is not None else load_benchmark_models(environ)
    remote_base_url, remote_api_key, remote_reason = _resolve_remote_config(environ)
    local_base_url = environ.get("BENCH_LOCAL_BASE_URL", "").strip()
    # Some servers (for example LM Studio) reject response_format=json_object; BENCH_JSON_MODE=off omits it.
    json_mode_enabled = parse_json_mode(environ.get("BENCH_JSON_MODE", ""))
    reasoning_effort = parse_reasoning_effort(
        environ.get("BENCH_REASONING_EFFORT", ""), name="BENCH_REASONING_EFFORT"
    )

    local_needed = any(m.provider == "local" for m in targets)
    local_available: set[str] | None = None
    local_reason: str | None = None
    if local_needed and not local_base_url:
        local_reason = "BENCH_LOCAL_BASE_URL no configurada"
    elif local_needed:
        local_available, local_reason = _probe_local_models(
            local_base_url,
            transport=local_probe_transport,
        )

    results: list[ModelBenchmarkResult] = []
    for spec in targets:
        if spec.provider == "remote":
            if remote_reason or not remote_base_url or not remote_api_key:
                results.append(
                    ModelBenchmarkResult(
                        spec=spec,
                        status="not_measured",
                        reason=remote_reason or "Proveedor remoto no disponible",
                        total_cases=len(cases),
                    )
                )
                continue

            def _make_remote_client(
                target: ModelSpec,
                base_url: str = remote_base_url,
                api_key: str = remote_api_key,
            ) -> LLMClient:
                return OpenAILLMClient(
                    base_url=base_url,
                    api_key=api_key,
                    model=target.model_id,
                    transport=llm_transport,
                    json_mode_enabled=json_mode_enabled,
                    reasoning_effort=reasoning_effort,
                )

            results.append(evaluate_model(spec, _make_remote_client, cases=cases))
        else:
            if local_reason is not None or local_available is None:
                results.append(
                    ModelBenchmarkResult(
                        spec=spec,
                        status="not_measured",
                        reason=local_reason
                        or f"Servidor local no disponible en {local_base_url}",
                        total_cases=len(cases),
                    )
                )
                continue

            if spec.model_id not in local_available:
                results.append(
                    ModelBenchmarkResult(
                        spec=spec,
                        status="not_measured",
                        reason=f"Modelo '{spec.model_id}' no disponible en el servidor local",
                        total_cases=len(cases),
                    )
                )
                continue

            def _make_local_client(
                target: ModelSpec,
                base_url: str = local_base_url,
            ) -> LLMClient:
                return OpenAILLMClient(
                    base_url=base_url,
                    api_key="",
                    model=target.model_id,
                    transport=llm_transport,
                    json_mode_enabled=json_mode_enabled,
                    reasoning_effort=reasoning_effort,
                )

            results.append(evaluate_model(spec, _make_local_client, cases=cases))

    return results


def _fmt_pct(value: float | None) -> str:
    if value is None:
        return "-"
    return f"{value * 100:.1f}%"


def _fmt_ms(value: float | None) -> str:
    if value is None:
        return "-"
    return f"{value:.1f}"


def render_comparison_markdown(
    results: Sequence[ModelBenchmarkResult],
    winner: ModelBenchmarkResult | None,
    generated_at: datetime | None = None,
    total_cases: int = len(BENCHMARK_CASES),
) -> str:
    """Render the Markdown evidence report without including any API keys or secrets."""
    ts = (generated_at or datetime.now(UTC)).strftime("%Y-%m-%d %H:%M:%S UTC")

    lines: list[str] = [
        "# Comparación de Modelos LLM para el Agente (HU-24)",
        "",
        f"- **Fecha de ejecución:** {ts}",
        f"- **Conjunto fijo de evaluación:** {total_cases} solicitudes (`analyze`, `question`, `missing_info`, `out_of_scope`)",
        "- **Criterio de selección por defecto:** Mayor tasa de ruta correcta; desempate por menor latencia p95.",
        "- **Comando reproducible:** `node scripts/run_python.cjs -m agent.bench.compare_models`",
        "",
        "## Resultados por Modelo",
        "",
        "| Proveedor | Modelo | Estado | Ruta correcta | JSON válido 1.ª | Latencia p50 (ms) | Latencia p95 (ms) | Observaciones |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | --- |",
    ]

    for res in results:
        provider_label = "Remoto" if res.spec.provider == "remote" else "Local"
        if res.status == "measured":
            estado = "medido"
            obs = f"{res.total_cases}/{res.total_cases} casos ejecutados"
        else:
            estado = "no medido"
            obs = res.reason or "Proveedor o modelo no disponible"
        lines.append(
            f"| {provider_label} | `{res.spec.model_id}` | {estado} | "
            f"{_fmt_pct(res.route_accuracy)} | {_fmt_pct(res.first_try_json_rate)} | "
            f"{_fmt_ms(res.latency_p50_ms)} | {_fmt_ms(res.latency_p95_ms)} | {obs} |"
        )

    lines.extend(["", "## Selección de Modelo por Defecto", ""])
    if winner is not None:
        lines.append(
            f"- **Modelo seleccionado:** `{winner.spec.model_id}` "
            f"(ruta correcta: {_fmt_pct(winner.route_accuracy)}, "
            f"latencia p95: {_fmt_ms(winner.latency_p95_ms)} ms)."
        )
        lines.append(
            f"- **Valor recomendado para `LLM_MODEL` en `.env`:** `{winner.spec.model_id}`"
        )
    else:
        lines.append(
            "- **Resultado:** Ningún modelo estuvo disponible durante esta ejecución; "
            "todos quedaron marcados como `no medido` con su motivo explícito sin inventar cifras."
        )
        lines.append(
            "- **Valor configurado:** `LLM_MODEL` se define en el archivo `.env` (no hay modelo por defecto en el código)."
        )

    lines.append("")
    return "\n".join(lines)


def write_comparison_report(
    output_path: Path = DEFAULT_OUTPUT_PATH,
    results: Sequence[ModelBenchmarkResult] | None = None,
) -> tuple[list[ModelBenchmarkResult], ModelBenchmarkResult | None]:
    """Run benchmark (if results not provided) and write Markdown report to output_path."""
    final_results = list(results) if results is not None else run_benchmark()
    winner = select_default_model(final_results)
    markdown = render_comparison_markdown(
        final_results, winner, total_cases=len(BENCHMARK_CASES)
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(markdown, encoding="utf-8")
    return final_results, winner


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compara modelos remotos y locales (definidos por variables BENCH_*) para el agente."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Ruta del archivo Markdown de evidencia a generar.",
    )
    args = parser.parse_args(argv)
    results, winner = write_comparison_report(output_path=args.output)
    measured_count = sum(1 for r in results if r.status == "measured")
    winner_id = (
        winner.spec.model_id if winner is not None else "ninguno (todos no medidos)"
    )
    print(
        f"[HU-24] Modelos medidos: {measured_count}/{len(results)} | Seleccionado: {winner_id} | Reporte: {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
