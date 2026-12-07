"""Single source of truth of the cross-service contract.

One row per endpoint. `status` is "declared" (names and types exist, endpoint not built yet)
or "implemented" (endpoint, handler and web function exist and are verified by
tests/test_contracts.py). To implement a declared endpoint, build it and flip its status here.
"""

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SNAPSHOT_DIR = ROOT / "docs" / "contracts"


@dataclass(frozen=True)
class AppSpec:
    """Python application, its schemas module and its web types file."""

    name: str
    main_module: str
    schemas_module: str
    web_types_file: Path
    web_client_file: Path
    snapshot: Path


APPS = {
    "api": AppSpec(
        name="api",
        main_module="api.main",
        schemas_module="api.schemas",
        web_types_file=ROOT / "apps/web/src/services/api.ts",
        web_client_file=ROOT / "apps/web/src/services/api.ts",
        snapshot=SNAPSHOT_DIR / "api.openapi.json",
    ),
    "agent": AppSpec(
        name="agent",
        main_module="agent.main",
        schemas_module="agent.schemas",
        web_types_file=ROOT / "apps/web/src/services/agentTypes.ts",
        web_client_file=ROOT / "apps/web/src/services/agentApi.ts",
        snapshot=SNAPSHOT_DIR / "agent.openapi.json",
    ),
}


@dataclass(frozen=True)
class Endpoint:
    app: str
    method: str
    path: str
    handler: str
    model: str
    web_function: str | None
    web_type: str | None
    status: str
    request_model: str | None = None
    web_request_type: str | None = None


ENDPOINTS = [
    Endpoint(
        "api",
        "GET",
        "/health",
        "health_check",
        "HealthResponse",
        "checkHealth",
        "HealthResponse",
        "implemented",
    ),
    Endpoint(
        "api",
        "POST",
        "/predict",
        "predict_single",
        "PredictionResponse",
        "predictMessage",
        "PredictionResponse",
        "implemented",
    ),
    Endpoint(
        "api",
        "POST",
        "/predict/batch",
        "predict_batch_json",
        "BatchResponse",
        "predictBatchJson",
        "BatchResponse",
        "implemented",
    ),
    Endpoint(
        "api",
        "POST",
        "/predict/batch/csv",
        "predict_batch_csv",
        "BatchResponse",
        "predictBatchCsv",
        "BatchResponse",
        "implemented",
    ),
    Endpoint(
        "api",
        "POST",
        "/nlp/debug",
        "debug_nlp_pipeline",
        "NLPDebugResponse",
        "debugNLP",
        "NLPDebugResponse",
        "implemented",
    ),
    Endpoint(
        "api",
        "GET",
        "/history",
        "get_history",
        "HistoryResponse",
        "getHistory",
        "HistoryResponse",
        "implemented",
    ),
    Endpoint(
        "api",
        "GET",
        "/metrics",
        "get_metrics",
        "MetricsResponse",
        "getMetrics",
        "MetricsResponse",
        "implemented",
    ),
    Endpoint(
        "agent",
        "POST",
        "/agent/chat",
        "agent_chat",
        "AgentChatResponse",
        "sendAgentMessage",
        "AgentChatResponse",
        "implemented",
        request_model="AgentChatRequest",
        web_request_type="AgentChatRequest",
    ),
    Endpoint(
        "agent",
        "GET",
        "/health",
        "agent_health",
        "AgentHealthResponse",
        None,
        None,
        "implemented",
    ),
]

# Agent types shared with the web that are not the direct model of an endpoint.
# (python model, web type)
AGENT_TYPE_PAIRS = [
    ("Verdict", "Verdict"),
    ("ToolCall", "ToolCall"),
    ("HistoryTurn", "HistoryTurn"),
]

# Environment variables of the contract: must exist in .env.example and docker-compose.yml.
ENV_VARS = [
    "LLM_BASE_URL",
    "LLM_API_KEY",
    "LLM_MODEL",
    "LLM_JSON_MODE",
    "LLM_REASONING_EFFORT",
    "PREDICT_BASE_URL",
    "AGENT_DATABASE_URL",
    "VITE_AGENT_BASE_URL",
    "DATABASE_URL",
    "DB_USER",
    "DB_PASSWORD",
    "DB_NAME",
]
