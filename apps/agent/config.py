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
        "LLM_REASONING_EFFORT",
        "PREDICT_BASE_URL",
        "AGENT_DATABASE_URL",
    }
)
# Values that turn a switch off. LLM_JSON_MODE, BENCH_JSON_MODE, LLM_REASONING_EFFORT and
# BENCH_REASONING_EFFORT all accept the same set; for reasoning they mean reasoning_effort="none".
OFF_VALUES = frozenset({"false", "off", "0", "no", "none"})
# reasoning_effort levels sent as-is; "none" is reached through OFF_VALUES.
REASONING_EFFORT_LEVELS = ("minimal", "low", "medium", "high")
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
    llm_reasoning_effort: str | None = None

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
            llm_json_mode=parse_json_mode(os.getenv("LLM_JSON_MODE", "")),
            llm_reasoning_effort=parse_reasoning_effort(
                os.getenv("LLM_REASONING_EFFORT", "")
            ),
        )


def parse_json_mode(raw: str) -> bool:
    """Return False when the value is one of OFF_VALUES; empty or any other value keeps JSON mode on."""
    return raw.strip().lower() not in OFF_VALUES


def parse_reasoning_effort(raw: str, name: str = "LLM_REASONING_EFFORT") -> str | None:
    """Map a reasoning-effort setting to the reasoning_effort sent to the model; empty means not sent.

    Reasoning models (for example google/gemma-4-e2b in LM Studio) only stop reasoning with
    reasoning_effort="none"; every value in OFF_VALUES is an alias of "none". Any other value
    must be one of REASONING_EFFORT_LEVELS, so a typo fails at startup instead of reaching the
    provider.
    """
    value = raw.strip().lower()
    if not value:
        return None
    if value in OFF_VALUES:
        return "none"
    if value not in REASONING_EFFORT_LEVELS:
        raise ConfigError(
            f"Invalid {name} value {value!r}. "
            f"Use one of: {', '.join(REASONING_EFFORT_LEVELS)}, "
            f"or {', '.join(sorted(OFF_VALUES))} to turn reasoning off."
        )
    return value
