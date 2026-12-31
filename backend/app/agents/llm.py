"""Google Gemini Interactions API wrapper with strict JSON schema output & honest fallback.

- Uses the official modern `google-genai` SDK (`client.interactions.create`).
- Never fabricates fake LLM output: when `GEMINI_API_KEY` is missing or the API errors,
  returns `(None, "deterministic_fallback", latency_ms, reason)` so callers execute
  transparent deterministic logic and label the trace step accordingly.
"""

import asyncio
import time
from typing import TypeVar

from pydantic import BaseModel

from app.config import get_settings
from app.schemas import ExecutionMode

T = TypeVar("T", bound=BaseModel)


def _call_gemini_sync(prompt: str, schema_cls: type[T], api_key: str, model: str) -> T:
    from google import genai

    client = genai.Client(api_key=api_key, http_options={"timeout": 12000})
    interaction = client.interactions.create(
        model=model,
        input=prompt,
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": schema_cls.model_json_schema(),
        },
    )
    text = getattr(interaction, "output_text", None)
    if not text and getattr(interaction, "outputs", None):
        text = getattr(interaction.outputs[-1], "text", None)
    if not text:
        raise ValueError("Gemini returned empty output_text")
    return schema_cls.model_validate_json(text)


async def structured_llm_call(
    prompt: str,
    schema_cls: type[T],
    *,
    force_deterministic: bool = False,
) -> tuple[T | None, ExecutionMode, float, str | None]:
    """Run a structured Gemini call; fall back transparently if unconfigured or unavailable."""
    settings = get_settings()
    api_key = settings.gemini_api_key.strip()
    if force_deterministic:
        return None, "deterministic_fallback", 0.0, "Deterministic mode requested by policy."
    if not api_key:
        return None, "deterministic_fallback", 0.0, "GEMINI_API_KEY not configured."

    start = time.perf_counter()
    try:
        parsed = await asyncio.wait_for(
            asyncio.to_thread(_call_gemini_sync, prompt, schema_cls, api_key, settings.gemini_model),
            timeout=15.0,
        )
        latency = round((time.perf_counter() - start) * 1000, 1)
        return parsed, "llm", latency, None
    except Exception as exc:
        latency = round((time.perf_counter() - start) * 1000, 1)
        return None, "deterministic_fallback", latency, f"Gemini call failed ({type(exc).__name__}): {exc}"
