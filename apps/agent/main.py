"""SMS Sentinel - FastAPI microservice for the conversational security agent."""

from collections.abc import Callable
from datetime import UTC, datetime

import httpx
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from agent.config import AgentConfig
from agent.ports import AgentService
from agent.schemas import AgentChatRequest, AgentChatResponse, AgentHealthResponse


def _check_predict_health(predict_base_url: str, timeout_s: float = 2.0) -> bool:
    """Check whether the prediction API /health endpoint responds with HTTP 200."""
    url = f"{predict_base_url.rstrip('/')}/health"
    try:
        with httpx.Client(timeout=timeout_s) as client:
            response = client.get(url)
            return response.status_code == 200
    except httpx.HTTPError:
        return False


def create_app(
    service: AgentService | None = None,
    config: AgentConfig | None = None,
    predict_health_checker: Callable[[], bool] | None = None,
) -> FastAPI:
    """Build the FastAPI application with an optional injected AgentService."""
    resolved_config = config or AgentConfig.from_env()
    health_checker = predict_health_checker or (
        lambda: _check_predict_health(resolved_config.predict_base_url)
    )

    application = FastAPI(
        title="SMS Sentinel Agent Service",
        version="1.0.0",
        description="Conversational SMS security agent service",
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.get(
        "/health", response_model=AgentHealthResponse, status_code=status.HTTP_200_OK
    )
    def agent_health() -> AgentHealthResponse:
        predict_reachable = health_checker()
        return AgentHealthResponse(
            status="UP" if predict_reachable else "DEGRADED",
            model=resolved_config.llm_model,
            version="1.0.0",
            timestamp=datetime.now(UTC).isoformat(),
        )

    @application.post(
        "/agent/chat", response_model=AgentChatResponse, status_code=status.HTTP_200_OK
    )
    def agent_chat(request: AgentChatRequest) -> AgentChatResponse:
        if service is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Agent service is not configured",
            )
        return service.handle(request)

    application.state.agent_health = agent_health
    application.state.agent_chat = agent_chat
    return application


from agent.composition import build_default_app

app = build_default_app()
agent_health = app.state.agent_health
agent_chat = app.state.agent_chat
