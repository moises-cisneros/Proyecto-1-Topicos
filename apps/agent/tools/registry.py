"""Tool registry and runner enforcing whitelist, literal-substring, and call limits."""

import logging
from typing import Any

import httpx

from agent.limits import MAX_TOOL_CALLS, TOOL_TIMEOUT_S
from agent.schemas import ToolCall
from agent.tools.classify import classify_message

logger = logging.getLogger(__name__)

ALLOWED_TOOLS: frozenset[str] = frozenset({"classify_message"})


class ClassifyToolRunner:
    """ToolRunner implementation with strict whitelist, substring, and call-count guards."""

    def __init__(
        self,
        base_url: str | None = None,
        timeout_s: float = TOOL_TIMEOUT_S,
        max_calls: int = MAX_TOOL_CALLS,
        client: httpx.Client | None = None,
    ) -> None:
        self._base_url = base_url
        self._timeout_s = timeout_s
        self.max_calls = max_calls
        self._client = client
        self._call_count = 0
        self.rejected_attempts: list[dict[str, Any]] = []

    def reset(self) -> None:
        """Reset per-request call counter."""
        self._call_count = 0

    def _reject(self, name: str, arguments: Any, reason: str) -> ToolCall:
        safe_args = dict(arguments) if isinstance(arguments, dict) else {}
        self.rejected_attempts.append(
            {"name": name, "arguments": safe_args, "reason": reason}
        )
        logger.warning("Rejected tool call '%s': %s", name, reason)
        if name == "classify_message":
            return ToolCall(
                name="classify_message",
                arguments=safe_args,
                status="error",
                result=None,
                latency_ms=0,
            )
        return ToolCall.model_construct(
            name=name,
            arguments=safe_args,
            status="error",
            result=None,
            latency_ms=0,
        )

    def run(self, name: str, arguments: dict[str, Any], user_message: str) -> ToolCall:
        """Validate and execute one whitelisted tool call."""
        if name not in ALLOWED_TOOLS:
            return self._reject(name, arguments, "tool is not in ALLOWED_TOOLS")

        if self._call_count >= self.max_calls:
            return self._reject(
                name, arguments, f"max tool calls ({self.max_calls}) exceeded"
            )

        self._call_count += 1

        if not isinstance(arguments, dict):
            return self._reject(name, arguments, "arguments must be a dict")

        message_to_analyze = arguments.get("message_to_analyze")
        if not isinstance(message_to_analyze, str) or not message_to_analyze.strip():
            return self._reject(
                name, arguments, "message_to_analyze must be a non-empty string"
            )

        if message_to_analyze not in user_message:
            return self._reject(
                name,
                arguments,
                "message_to_analyze must be a literal substring of user_message",
            )

        return classify_message(
            message_to_analyze,
            base_url=self._base_url,
            timeout_s=self._timeout_s,
            client=self._client,
        )
