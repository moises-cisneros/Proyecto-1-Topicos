"""Configuration loader for the SMS Sentinel agent service.

Endpoints, models and credentials are never hardcoded: they must come from
environment variables (or from the project-root ``.env`` file when the service starts).
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

REQUIRED_VARS = ("LLM_BASE_URL", "LLM_MODEL", "PREDICT_BASE_URL")
# Only these keys are read from the .env file; any other entry is ignored.
ALLOWED_ENV_KEYS = frozenset(
    {
        "LLM_BASE_URL",
        "LLM_API_KEY",
        "LLM_MODEL",
        "LLM_JSON_MODE",
        "PREDICT_BASE_URL",
        "AGENT_DATABASE_URL",
    }
)
ROOT_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


class ConfigError(RuntimeError):
    """Raised when required environment configuration is missing."""


def load_dotenv_file(
    dotenv_path: Path | None = None,
    allowed_keys: frozenset[str] = ALLOWED_ENV_KEYS,
) -> None:
    """Load allowed KEY=VALUE pairs from a .env file without overriding existing variables."""
    path = dotenv_path or ROOT_ENV_PATH
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key in allowed_keys and key not in os.environ:
            os.environ[key] = value


@dataclass(frozen=True)
class AgentConfig:
    """Runtime settings for the agent service."""

    llm_base_url: str = ""
    llm_api_key: str = field(default="", repr=False)
    llm_model: str = ""
    predict_base_url: str = ""
    llm_json_mode: bool = True

    @classmethod
    def from_env(cls, load_dotenv: bool = False) -> "AgentConfig":
        """Build configuration from environment variables; endpoints and model are required."""
        if load_dotenv:
            load_dotenv_file()

        missing = [name for name in REQUIRED_VARS if not os.getenv(name, "").strip()]
        if missing:
            raise ConfigError(
                f"Missing required environment variables: {', '.join(missing)}. "
                "Define them in the project .env file."
            )

        return cls(
            llm_base_url=os.getenv("LLM_BASE_URL", "").strip(),
            llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
            llm_model=os.getenv("LLM_MODEL", "").strip(),
            predict_base_url=os.getenv("PREDICT_BASE_URL", "").strip(),
            # Some providers reject response_format=json_object; set LLM_JSON_MODE=off for them.
            llm_json_mode=os.getenv("LLM_JSON_MODE", "").strip().lower()
            not in {"off", "false", "0"},
        )
