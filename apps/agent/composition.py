"""Composition root for the SMS Sentinel agent service."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import FastAPI

from agent.config import AgentConfig
from agent.llm_client import OpenAILLMClient
from agent.ports import LLMClient, RunRecorder, ToolRunner
from agent.service import RouterAgentService
from agent.storage.repository import DbRunRecorder
from agent.tools.registry import ClassifyToolRunner


def build_default_service(
    config: AgentConfig | None = None,
    llm_client: LLMClient | None = None,
    tool_runner: ToolRunner | None = None,
    run_recorder: RunRecorder | None = None,
    database_url: str | None = None,
) -> RouterAgentService:
    """Wire RouterAgentService with real adapters from environment configuration."""
    resolved_config = config or AgentConfig.from_env()
    resolved_llm = llm_client or OpenAILLMClient(
        base_url=resolved_config.llm_base_url,
        api_key=resolved_config.llm_api_key,
        model=resolved_config.llm_model,
        json_mode_enabled=resolved_config.llm_json_mode,
        reasoning_effort=resolved_config.llm_reasoning_effort,
    )
    resolved_tool_runner = tool_runner or ClassifyToolRunner(
        base_url=resolved_config.predict_base_url,
    )
    resolved_recorder = run_recorder or DbRunRecorder(database_url=database_url)
    return RouterAgentService(
        llm=resolved_llm,
        tool_runner=resolved_tool_runner,
        run_recorder=resolved_recorder,
        model=resolved_config.llm_model,
    )


def build_default_app(
    config: AgentConfig | None = None,
    llm_client: LLMClient | None = None,
    tool_runner: ToolRunner | None = None,
    run_recorder: RunRecorder | None = None,
    predict_health_checker: Callable[[], bool] | None = None,
    database_url: str | None = None,
) -> FastAPI:
    """Create the FastAPI application wired with real default adapters."""
    from agent.main import create_app

    resolved_config = config or AgentConfig.from_env(load_dotenv=True)
    service = build_default_service(
        config=resolved_config,
        llm_client=llm_client,
        tool_runner=tool_runner,
        run_recorder=run_recorder,
        database_url=database_url,
    )
    return create_app(
        service=service,
        config=resolved_config,
        predict_health_checker=predict_health_checker,
    )
