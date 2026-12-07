"""JSON-line logging configuration and sanitization helpers for agent runs."""

from __future__ import annotations

import json
import logging
import os
import re
import sys
from pathlib import Path
from typing import Any, TextIO

from agent.limits import MAX_MESSAGE_CHARS
from agent.ports import AgentRunRecord

DEFAULT_AGENT_LOGGER_NAME = "sms_sentinel.agent"

_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"sk-[A-Za-z0-9_-]{8,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{16,}"),
    re.compile(r"(Bearer\s+)[A-Za-z0-9._-]+", re.IGNORECASE),
    re.compile(
        r"((?:api[_-]?key|token|secret|password)\s*[=:]\s*)[^\s,;\"']+", re.IGNORECASE
    ),
    re.compile(r"(://[^:\s/]+:)[^@\s]+(@)"),
)


def truncate_text(text: str, max_chars: int = MAX_MESSAGE_CHARS) -> str:
    """Truncates text so its length never exceeds max_chars."""
    if max_chars <= 0:
        return ""
    if len(text) <= max_chars:
        return text
    if max_chars <= 3:
        return text[:max_chars]
    return text[: max_chars - 3] + "..."


def redact_secrets(text: str) -> str:
    """Redacts API keys, bearer tokens, credentials in URLs and configured LLM_API_KEY."""
    sanitized = text
    env_key = os.getenv("LLM_API_KEY", "").strip()
    if env_key:
        sanitized = sanitized.replace(env_key, "[REDACTED]")

    for pattern in _SECRET_PATTERNS:
        if pattern.groups == 2:
            sanitized = pattern.sub(r"\1[REDACTED]\2", sanitized)
        elif pattern.groups == 1:
            sanitized = pattern.sub(r"\1[REDACTED]", sanitized)
        else:
            sanitized = pattern.sub("[REDACTED]", sanitized)
    return sanitized


def sanitize_text(text: str, max_chars: int = MAX_MESSAGE_CHARS) -> str:
    """Redacts secrets and truncates text to max_chars."""
    return truncate_text(redact_secrets(text), max_chars=max_chars)


def sanitize_value(value: Any, max_chars: int = MAX_MESSAGE_CHARS) -> Any:
    """Recursively sanitizes strings inside dicts and lists."""
    if isinstance(value, str):
        return sanitize_text(value, max_chars=max_chars)
    if isinstance(value, dict):
        return {k: sanitize_value(v, max_chars=max_chars) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize_value(item, max_chars=max_chars) for item in value]
    return value


class JsonLineFormatter(logging.Formatter):
    """Formats each log record as a single JSON line."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": self.formatTime(record, datefmt="%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": sanitize_text(record.getMessage()),
        }
        run_payload = getattr(record, "run_payload", None)
        if isinstance(run_payload, dict):
            payload.update(sanitize_value(run_payload))
        return json.dumps(payload, ensure_ascii=False, default=str)


def build_run_log_payload(
    run: AgentRunRecord, db_error: str | None = None
) -> dict[str, Any]:
    """Builds a sanitized JSON-serializable summary of an AgentRunRecord."""
    verdict_data = (
        sanitize_value(run.verdict.model_dump()) if run.verdict is not None else None
    )
    tool_calls_data = sanitize_value([tc.model_dump() for tc in run.tool_calls])
    payload: dict[str, Any] = {
        "run_id": run.run_id,
        "created_at": run.created_at.isoformat(),
        "route": run.route.value,
        "message_chars": len(run.user_message),
        "tool_calls": tool_calls_data,
        "verdict": verdict_data,
        "error": sanitize_text(run.error) if run.error is not None else None,
        "model": run.model,
        "latency_ms": run.latency_ms,
    }
    if db_error:
        payload["db_error"] = sanitize_text(db_error)
    return payload


def configure_agent_logging(
    level: int = logging.INFO,
    stream: TextIO | None = None,
    log_file: str | Path | None = None,
    logger_name: str = DEFAULT_AGENT_LOGGER_NAME,
) -> logging.Logger:
    """Configures and returns a logger emitting one JSON line per record."""
    logger = logging.getLogger(logger_name)
    logger.setLevel(level)
    formatter = JsonLineFormatter()

    if stream is not None or log_file is not None or not logger.handlers:
        logger.handlers.clear()
        target_stream = stream if stream is not None else sys.stdout
        stream_handler = logging.StreamHandler(target_stream)
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)

        if log_file is not None:
            file_path = Path(log_file)
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(file_path, encoding="utf-8")
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)

    return logger
