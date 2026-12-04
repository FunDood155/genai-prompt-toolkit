"""Gemini client, transient request retries, and local response validation."""

import os
from pathlib import Path
from time import perf_counter, sleep
from typing import Type, TypeVar

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.5-flash-lite"
T = TypeVar("T", bound=BaseModel)

_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
_MAX_ATTEMPTS = 3


class ToolkitError(RuntimeError):
    """An error the CLI can display without a traceback."""


class SetupError(ToolkitError):
    """Gemini credentials are missing."""


class GenerationError(ToolkitError):
    """Gemini could not complete a request."""


class InvalidResponseError(GenerationError):
    """Gemini completed a request but returned unusable content."""

    def __init__(self, message: str, raw_text: str, latency_seconds: float):
        super().__init__(message)
        self.raw_text = raw_text
        self.latency_seconds = latency_seconds


def require_api_key() -> str:
    """Return the configured key or explain how to set it."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        raise SetupError(
            "Set GEMINI_API_KEY in .env or in your environment. "
            "Copy .env.example to .env to get started."
        )
    return api_key


def rate_limit_buffer() -> None:
    """Pause for one second between calls in multi-request runs."""
    sleep(1)


def _generate(
    prompt: str, config: types.GenerateContentConfig, model: str
) -> tuple[str, float]:
    api_key = require_api_key()
    started = perf_counter()
    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=60_000))
    try:
        for attempt in range(_MAX_ATTEMPTS):
            try:
                response = client.models.generate_content(
                    model=model, contents=prompt, config=config
                )
            except errors.APIError as exc:
                if exc.code not in _RETRYABLE_STATUS_CODES or attempt == _MAX_ATTEMPTS - 1:
                    raise GenerationError(
                        f"Gemini request failed (HTTP {exc.code}). "
                        "Check your key, model availability, and quota."
                    ) from exc
                sleep(2 ** (attempt + 1))
                if exc.code == 429:
                    rate_limit_buffer()
                continue

            elapsed = perf_counter() - started
            raw_text = response.text or ""
            if not raw_text.strip():
                raise InvalidResponseError(
                    "Gemini returned no text. Check the input and try again.",
                    raw_text,
                    elapsed,
                )
            return raw_text, elapsed
    finally:
        # The SDK's initial 1.0 release did not expose a client close method.
        close = getattr(client, "close", None)
        if close is not None:
            close()

    raise GenerationError("Gemini request attempts were exhausted.")


def generate_text(
    prompt: str,
    system_instruction: str | None = None,
    temperature: float = 0.2,
    model: str = DEFAULT_MODEL,
) -> tuple[str, float]:
    """Generate free-form text and measure request time in seconds."""
    config = types.GenerateContentConfig(
        system_instruction=system_instruction, temperature=temperature
    )
    return _generate(prompt, config, model)


def generate_structured(
    prompt: str,
    schema: Type[T],
    system_instruction: str | None = None,
    temperature: float = 0.1,
    model: str = DEFAULT_MODEL,
) -> tuple[T, float]:
    """Return a locally validated Pydantic model and request time in seconds."""
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        temperature=temperature,
        response_mime_type="application/json",
        response_schema=schema,
    )
    raw_text, elapsed = _generate(prompt, config, model)
    try:
        return schema.model_validate_json(raw_text, strict=True), elapsed
    except ValidationError as exc:
        raise InvalidResponseError(
            f"Gemini response failed validation for {schema.__name__}.",
            raw_text,
            elapsed,
        ) from exc
