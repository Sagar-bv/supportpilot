
import logging
import os
import time
from typing import Any, Callable

from dotenv import load_dotenv
from groq import (
    Groq,
    APIConnectionError as GroqConnectionError,
    APITimeoutError as GroqTimeoutError,
    RateLimitError as GroqRateLimitError,
    InternalServerError as GroqServerError,
)
from google import genai
from google.genai import errors as gemini_errors
from app.services.pii_protection import sanitize_pii

load_dotenv()

logger = logging.getLogger(__name__)

GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")


class _EmptyProviderResponseError(Exception):
    """Raised when an LLM provider returns no usable text."""


def _generate_groq(
    prompt: str,
    system_prompt: str,
    temperature: float,
    max_tokens: int,
) -> str:
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured")

    client = Groq(
        api_key=api_key,
        timeout=20.0,
        max_retries=0,
    )

    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
    )

    return (response.choices[0].message.content or "").strip()


def _generate_gemini(
    prompt: str,
    system_prompt: str,
    temperature: float,
    max_output_tokens: int,
) -> str:
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    client = genai.Client(
        api_key=api_key,
        http_options={"timeout": 20000},
    )

    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
        config={
            "system_instruction": system_prompt,
            "temperature": temperature,
            "max_output_tokens": max_output_tokens,
        },
    )

    return (response.text or "").strip()


def _get_http_status(exc: Exception) -> int | None:
    status_code = getattr(exc, "status_code", None)

    if status_code is None:
        status_code = getattr(exc, "code", None)

    try:
        return int(status_code) if status_code is not None else None
    except (TypeError, ValueError):
        return None


def _is_permanent_error(exc: Exception) -> bool:
    status_code = _get_http_status(exc)

    if status_code in (400, 401, 403, 404):
        return True

    return isinstance(exc, (ValueError, RuntimeError))


def _is_temporary_error(exc: Exception) -> bool:
    if isinstance(exc, _EmptyProviderResponseError):
        return True

    status_code = _get_http_status(exc)

    if status_code == 429 or status_code in (500, 502, 503, 504):
        return True

    if isinstance(
        exc,
        (
            GroqConnectionError,
            GroqTimeoutError,
            GroqRateLimitError,
            GroqServerError,
        ),
    ):
        return True

    if isinstance(exc, gemini_errors.APIError):
        return status_code == 429 or status_code in (500, 502, 503, 504)

    return False


def generate_text(
    prompt: str,
    system_prompt: str,
    *,
    temperature: float = 0.2,
    groq_max_tokens: int = 1000,
    gemini_max_output_tokens: int = 250,
) -> dict[str, Any]:
    """
    Generate text using the configured primary provider and fallback.

    Returns:
        text, provider, model, and latency_ms.
    """
    prompt = sanitize_pii(prompt)

    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("The generation prompt cannot be empty")

    if not isinstance(system_prompt, str) or not system_prompt.strip():
        raise ValueError("The system prompt cannot be empty")

    if (
        isinstance(temperature, bool)
        or not isinstance(temperature, (int, float))
        or not 0 <= temperature <= 2
    ):
        raise ValueError("temperature must be between 0 and 2")

    if (
        isinstance(groq_max_tokens, bool)
        or not isinstance(groq_max_tokens, int)
        or groq_max_tokens < 1
    ):
        raise ValueError("groq_max_tokens must be a positive integer")

    if (
        isinstance(gemini_max_output_tokens, bool)
        or not isinstance(gemini_max_output_tokens, int)
        or gemini_max_output_tokens < 1
    ):
        raise ValueError(
            "gemini_max_output_tokens must be a positive integer"
        )

    primary = os.getenv("LLM_PRIMARY_PROVIDER", "groq").strip().lower()
    fallback = os.getenv("LLM_FALLBACK_PROVIDER", "gemini").strip().lower()

    providers: dict[str, Callable[[], str]] = {
        "groq": lambda: _generate_groq(
            prompt,
            system_prompt,
            float(temperature),
            groq_max_tokens,
        ),
        "gemini": lambda: _generate_gemini(
            prompt,
            system_prompt,
            float(temperature),
            gemini_max_output_tokens,
        ),
    }

    if primary not in providers or fallback not in providers:
        raise ValueError(
            "Unsupported LLM provider configuration. Use groq or gemini."
        )

    order = [primary]

    if fallback != primary:
        order.append(fallback)

    attempted = []

    for provider in order:
        started = time.perf_counter()
        attempted.append(provider)

        try:
            text = providers[provider]()

            if not isinstance(text, str) or not text.strip():
                raise _EmptyProviderResponseError(
                    f"The {provider} provider returned empty text"
                )

            model = GROQ_MODEL if provider == "groq" else GEMINI_MODEL

            logger.info(
                "Text generated successfully: provider=%s model=%s",
                provider,
                model,
            )

            return {
                "text": text,
                "provider": provider,
                "model": model,
                "latency_ms": round(
                    (time.perf_counter() - started) * 1000
                ),
            }

        except Exception as exc:
            status_code = _get_http_status(exc)

            logger.warning(
                "LLM provider failed: provider=%s exception=%s "
                "http_status=%s",
                provider,
                type(exc).__name__,
                status_code,
            )

            if _is_permanent_error(exc):
                raise RuntimeError(
                    "Text generation is misconfigured or the provider "
                    "rejected the request. Check provider and model "
                    "configuration."
                ) from exc

            if not _is_temporary_error(exc):
                logger.exception(
                    "Unexpected text-generation failure: provider=%s",
                    provider,
                )
                raise RuntimeError(
                    "Text generation failed unexpectedly"
                ) from exc

            logger.warning(
                "Temporary provider failure; checking fallback: %s",
                provider,
            )

    logger.error(
        "All configured text-generation providers failed: providers=%s",
        attempted,
    )

    raise RuntimeError(
        "All configured text-generation providers are temporarily unavailable"
    )
