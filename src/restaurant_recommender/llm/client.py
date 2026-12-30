"""Google Gemini client configured from .env (google-genai SDK)."""

from __future__ import annotations

import logging
from typing import Protocol

from google import genai
from google.genai import types

from restaurant_recommender import config
from restaurant_recommender.catalog.models import LLMRankingResponse

logger = logging.getLogger(__name__)


class GeminiConfigError(RuntimeError):
    """Raised when Gemini credentials/config are missing or invalid."""


class GeminiClientError(RuntimeError):
    """Raised when a Gemini API call fails."""


class LLMClient(Protocol):
    def generate(self, *, system_instruction: str, user_message: str) -> str: ...


class GeminiClient:
    """Thin wrapper around the Google Gen AI SDK with JSON response mode."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model_name: str | None = None,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> None:
        self.api_key = (api_key if api_key is not None else config.GEMINI_API_KEY).strip()
        self.model_name = model_name or config.GEMINI_MODEL
        self.temperature = (
            config.GEMINI_TEMPERATURE if temperature is None else temperature
        )
        self.max_output_tokens = (
            config.GEMINI_MAX_OUTPUT_TOKENS
            if max_output_tokens is None
            else max_output_tokens
        )

        if not self.api_key:
            raise GeminiConfigError(
                "GEMINI_API_KEY is missing. Add it to your .env file "
                "(see .env.example) and restart the process."
            )
        if not self.model_name:
            raise GeminiConfigError("GEMINI_MODEL is empty; set it in .env.")

        timeout_ms = max(1000, int(config.GEMINI_TIMEOUT_MS))
        self._client = genai.Client(
            api_key=self.api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )

    def generate(self, *, system_instruction: str, user_message: str) -> str:
        try:
            response = self._client.models.generate_content(
                model=self.model_name,
                contents=user_message,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=self.temperature,
                    max_output_tokens=self.max_output_tokens,
                    response_mime_type="application/json",
                    response_schema=LLMRankingResponse,
                ),
            )
        except Exception as exc:  # noqa: BLE001 - wrap provider errors
            raise GeminiClientError(f"Gemini API call failed: {exc}") from exc

        text = _response_text(response)
        if not text:
            raise GeminiClientError("Gemini returned an empty response.")
        logger.info(
            "Gemini response received model=%s chars=%s",
            self.model_name,
            len(text),
        )
        return text


def _response_text(response: object) -> str:
    text = getattr(response, "text", None)
    if isinstance(text, str) and text.strip():
        return text.strip()

    # Some models return structured/parsed content without .text populated.
    parsed = getattr(response, "parsed", None)
    if parsed is not None:
        try:
            if hasattr(parsed, "model_dump_json"):
                return parsed.model_dump_json()
            import json

            return json.dumps(parsed)
        except Exception:  # noqa: BLE001
            pass

    candidates = getattr(response, "candidates", None) or []
    chunks: list[str] = []
    for candidate in candidates:
        content = getattr(candidate, "content", None)
        parts = getattr(content, "parts", None) or []
        for part in parts:
            part_text = getattr(part, "text", None)
            if part_text:
                chunks.append(str(part_text))
    return "\n".join(chunks).strip()
