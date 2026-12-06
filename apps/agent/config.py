"""Configuration loader for the SMS Sentinel agent service."""

import os
from dataclasses import dataclass, field

DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434/v1"
DEFAULT_OLLAMA_MODEL = "llama3.2:3b"
DEFAULT_WORKERS_AI_MODEL = "@cf/mistralai/mistral-small-3.1-24b-instruct"
DEFAULT_PREDICT_BASE_URL = "http://api:8000"


@dataclass(frozen=True)
class AgentConfig:
    """Runtime settings for the agent service."""

    llm_base_url: str = DEFAULT_OLLAMA_BASE_URL
    llm_api_key: str = field(default="", repr=False)
    llm_model: str = DEFAULT_OLLAMA_MODEL
    predict_base_url: str = DEFAULT_PREDICT_BASE_URL

    @classmethod
    def from_env(cls) -> "AgentConfig":
        """Build configuration from environment variables with safe defaults."""
        raw_base_url = os.getenv("LLM_BASE_URL", "").strip()
        raw_api_key = os.getenv("LLM_API_KEY", "").strip()
        raw_model = os.getenv("LLM_MODEL", "").strip()
        raw_predict_url = os.getenv("PREDICT_BASE_URL", "").strip()

        base_url = raw_base_url or DEFAULT_OLLAMA_BASE_URL
        if raw_model:
            model = raw_model
        elif "cloudflare.com" in base_url.lower():
            model = DEFAULT_WORKERS_AI_MODEL
        else:
            model = DEFAULT_OLLAMA_MODEL

        predict_base_url = raw_predict_url or DEFAULT_PREDICT_BASE_URL

        return cls(
            llm_base_url=base_url,
            llm_api_key=raw_api_key,
            llm_model=model,
            predict_base_url=predict_base_url,
        )
