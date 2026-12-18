"""Groq LLM client and streaming logic for nishad.exe."""

from functools import lru_cache
import math
import re
import time

from django.conf import settings
from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    Groq,
    RateLimitError,
)

from core.prompts import get_system_prompt

API_ERROR_MESSAGE = (
    "Oops! My second brain seems to be having a little trouble. Try again in a moment."
)
RATE_LIMIT_MESSAGE = (
    "Too many questions at once! Even a second brain needs a little break. Haha!"
)
NETWORK_ERROR_MESSAGE = (
    "Looks like the connection was interrupted. Please try again."
)


class ChatServiceError(Exception):
    """User-facing error from the chatbot backend."""


def _parse_wait_seconds(exc) -> float | None:
    """Extract wait time in seconds from Groq's retry-after header or message."""
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None) if response else None
    if headers:
        retry_after = headers.get("retry-after") or headers.get("Retry-After")
        if retry_after:
            try:
                return float(retry_after)
            except (TypeError, ValueError):
                pass

    # Fallback: parse phrases like "try again in 2m15s" or "try again in 12.5s"
    text = str(exc)
    min_sec = re.search(r"try again in\s+(?:(\d+)m)?([\d.]+)s", text, re.IGNORECASE)
    if min_sec:
        minutes = float(min_sec.group(1) or 0)
        seconds = float(min_sec.group(2) or 0)
        return minutes * 60 + seconds

    return None


def _format_rate_limit_message(exc) -> str:
    """Build a friendly rate-limit message including wait time when Groq provides one."""
    wait_seconds = _parse_wait_seconds(exc)
    if wait_seconds is None or wait_seconds <= 0:
        return RATE_LIMIT_MESSAGE

    if wait_seconds >= 60:
        minutes = math.ceil(wait_seconds / 60)
        unit = "minute" if minutes == 1 else "minutes"
        wait_text = f"about {minutes} {unit}"
    else:
        seconds = math.ceil(wait_seconds)
        unit = "second" if seconds == 1 else "seconds"
        wait_text = f"about {seconds} {unit}"

    return f"{RATE_LIMIT_MESSAGE} Please wait {wait_text} and try again."


def build_messages(conversation_history, user_message):
    """Build [system_prompt, *recent_history, current_user_message]."""
    max_history = max(0, settings.CHAT_MAX_HISTORY_MESSAGES)
    recent_history = conversation_history[-max_history:] if max_history else []

    messages = [{"role": "system", "content": get_system_prompt()}]
    for item in recent_history:
        if item.get("role") in ("user", "assistant") and item.get("content"):
            messages.append({"role": item["role"], "content": item["content"]})

    messages.append({"role": "user", "content": user_message})
    return messages


@lru_cache(maxsize=1)
def get_groq_client():
    """Create and reuse a single Groq client per process."""
    if not settings.GROQ_API_KEY:
        raise ChatServiceError(API_ERROR_MESSAGE)
    return Groq(
        api_key=settings.GROQ_API_KEY,
        timeout=settings.CHAT_REQUEST_TIMEOUT,
    )


def stream_chat_completion(conversation_history, user_message):
    """Yield plain-text content chunks from Groq streaming chat completions."""
    client = get_groq_client()
    messages = build_messages(conversation_history, user_message)

    try:
        stream = client.chat.completions.create(
            model=settings.GROQ_MODEL,
            messages=messages,
            max_tokens=settings.CHAT_MAX_OUTPUT_TOKENS,
            stream=True,
        )
        for chunk in stream:
            if chunk.choices:
                content = chunk.choices[0].delta.content
                if content:
                    yield content
                    time.sleep(0.05)

    except RateLimitError as exc:
        raise ChatServiceError(_format_rate_limit_message(exc))
    except APIStatusError as exc:
        if getattr(exc, "status_code", None) == 429 or "rate_limit" in str(exc).lower():
            raise ChatServiceError(_format_rate_limit_message(exc))
        raise ChatServiceError(API_ERROR_MESSAGE)
    except (APITimeoutError, APIConnectionError):
        raise ChatServiceError(NETWORK_ERROR_MESSAGE)
    except Exception:
        raise ChatServiceError(API_ERROR_MESSAGE)
