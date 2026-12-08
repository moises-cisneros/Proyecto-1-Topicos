"""OpenAI-compatible LLM client adapter for any provider exposing /chat/completions."""

import json
import re
from typing import Any

import httpx

from agent.limits import LLM_TIMEOUT_S
from agent.ports import LLMUnavailableError

_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def strip_code_fences(raw: str) -> str:
    """Remove a surrounding Markdown code fence (```json ... ```) that some models add around JSON."""
    text = raw.strip()
    if text.startswith("```"):
        text = _FENCE_RE.sub("", text).strip()
    return text


class LLMClientError(LLMUnavailableError):
    """Raised when the LLM provider fails, times out, or returns invalid JSON."""


class OpenAILLMClient:
    """Chat completion client compatible with OpenAI `/chat/completions` endpoints."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout_s: float = LLM_TIMEOUT_S,
        transport: httpx.BaseTransport | None = None,
        json_mode_enabled: bool = True,
        reasoning_effort: str | None = None,
    ) -> None:
        self.json_mode_enabled = json_mode_enabled
        self.reasoning_effort = reasoning_effort
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key
        self.model = model
        self.timeout_s = timeout_s
        self._transport = transport

    def __repr__(self) -> str:
        return f"OpenAILLMClient(base_url={self.base_url!r}, model={self.model!r}, timeout_s={self.timeout_s!r})"

    def complete(self, messages: list[dict[str, str]], json_mode: bool) -> str:
        """Send chat completion request with temperature=0 and retry once on invalid JSON."""
        url = f"{self.base_url}/chat/completions"
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0,
        }
        if self.reasoning_effort:
            payload["reasoning_effort"] = self.reasoning_effort
        if json_mode and self.json_mode_enabled:
            payload["response_format"] = {"type": "json_object"}

        for attempt in range(2):
            content = self._post_completion(
                url, headers, payload, allow_json_retry=(attempt == 0)
            )
            if content is None:
                continue

            if json_mode:
                # Callers receive bare JSON (see LLMClient.complete), so the fence is removed once here.
                content = strip_code_fences(content)
                try:
                    json.loads(content)
                except json.JSONDecodeError as exc:
                    if attempt == 0:
                        continue
                    raise LLMClientError(
                        "LLM returned invalid JSON content after retry"
                    ) from exc

            return content

        raise LLMClientError("LLM failed to return a valid response after retry")

    def _post_completion(
        self,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any],
        allow_json_retry: bool,
    ) -> str | None:
        try:
            with httpx.Client(
                timeout=self.timeout_s, transport=self._transport
            ) as client:
                response = client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise LLMClientError(
                f"LLM request timed out after {self.timeout_s}s"
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMClientError(f"LLM transport error: {type(exc).__name__}") from exc

        if response.status_code >= 400:
            raise LLMClientError(f"LLM provider returned HTTP {response.status_code}")

        try:
            data = response.json()
        except ValueError as exc:
            if allow_json_retry:
                return None
            raise LLMClientError("LLM provider returned invalid JSON payload") from exc

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            if allow_json_retry:
                return None
            raise LLMClientError(
                "LLM provider response missing choices[0].message.content"
            ) from exc

        if not isinstance(content, str):
            if allow_json_retry:
                return None
            raise LLMClientError("LLM provider returned non-string message content")

        return content
