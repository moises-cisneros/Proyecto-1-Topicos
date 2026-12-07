"""Classification tool that delegates SMS analysis to POST /predict."""

import logging
import os
import time

import httpx
from pydantic import ValidationError

from agent.limits import TOOL_TIMEOUT_S
from agent.schemas import ToolCall, Verdict

logger = logging.getLogger(__name__)


def _resolve_base_url(base_url: str | None) -> str:
    resolved = base_url or os.getenv("PREDICT_BASE_URL")
    if not resolved:
        raise ValueError("PREDICT_BASE_URL is not configured")
    return resolved.rstrip("/")


def _elapsed_ms(start: float) -> int:
    return int(round((time.perf_counter() - start) * 1000))


def _build_verdict(payload: object, fallback_text: str) -> Verdict:
    if not isinstance(payload, dict):
        raise ValueError("Invalid /predict response payload type")
    return Verdict(
        label=payload["label"],
        spam_probability=payload["spam_probability"],
        ham_probability=payload["ham_probability"],
        risk_level=payload["risk_level"],
        detected_tokens=payload.get("detected_tokens") or [],
        text=payload.get("text") if payload.get("text") is not None else fallback_text,
    )


def classify_message(
    message_to_analyze: str,
    base_url: str | None = None,
    timeout_s: float = TOOL_TIMEOUT_S,
    client: httpx.Client | None = None,
) -> ToolCall:
    """Call POST /predict with a bounded timeout and return a ToolCall record."""
    arguments = {"message_to_analyze": message_to_analyze}
    start = time.perf_counter()

    try:
        if client is not None:
            response = client.post(
                "/predict", json={"text": message_to_analyze}, timeout=timeout_s
            )
        else:
            with httpx.Client(
                base_url=_resolve_base_url(base_url), timeout=timeout_s
            ) as temp_client:
                response = temp_client.post(
                    "/predict", json={"text": message_to_analyze}, timeout=timeout_s
                )
        response.raise_for_status()
        verdict = _build_verdict(response.json(), fallback_text=message_to_analyze)
    except httpx.TimeoutException as exc:
        logger.warning("POST /predict timed out after %ss: %s", timeout_s, exc)
        return ToolCall(
            name="classify_message",
            arguments=arguments,
            status="timeout",
            result=None,
            latency_ms=_elapsed_ms(start),
        )
    except (httpx.HTTPError, ValueError, KeyError, TypeError, ValidationError) as exc:
        logger.warning("POST /predict failed: %s", exc)
        return ToolCall(
            name="classify_message",
            arguments=arguments,
            status="error",
            result=None,
            latency_ms=_elapsed_ms(start),
        )

    return ToolCall(
        name="classify_message",
        arguments=arguments,
        status="ok",
        result=verdict,
        latency_ms=_elapsed_ms(start),
    )
