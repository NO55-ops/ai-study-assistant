"""Provider-neutral AI access with timeouts, bounded retries and JSON repair.

The application talks to an OpenAI-compatible chat-completions API. That covers
OpenAI itself, OpenRouter, local Ollama and most hosted alternatives, so the
provider can change through configuration instead of edits in every endpoint.

This module owns four things the endpoints used to duplicate or omit:

* a small provider abstraction (one profile = one base URL, key and model);
* a request timeout and a bounded number of retries for transient failures;
* an optional fallback profile used only after the primary is exhausted;
* a validate-and-repair path for JSON responses.

It never logs a prompt, a document, an API key or a raw provider response.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urlparse

import httpx
from openai import AsyncOpenAI

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_SECONDS = 60.0
DEFAULT_MAX_RETRIES = 2
DEFAULT_BACKOFF_SECONDS = 0.6
MAX_BACKOFF_SECONDS = 8.0
MAX_TIMEOUT_SECONDS = 300.0
MAX_RETRIES_CAP = 5

DEFAULT_OPENROUTER_MODEL = "openrouter/free"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_OLLAMA_MODEL = "gemma4:12b"
OLLAMA_BASE_URL = "http://localhost:11434/v1"
OPENAI_BASE_URL = "https://api.openai.com/v1"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


class AIError(RuntimeError):
    """Base class for AI failures that are safe to show to a student."""


class AINotConfiguredError(AIError):
    """No usable provider profile is configured."""


class AITimeoutError(AIError):
    """Every attempt timed out."""


class AIRateLimitError(AIError):
    """The provider kept answering 429."""


class AIAuthError(AIError):
    """The provider rejected the credentials or the model."""


class AIUnavailableError(AIError):
    """The provider failed for a transient reason after every attempt."""


class AIEmptyResponseError(AIError):
    """The model answered with no text."""


class AIInvalidJSONError(AIError):
    """The model did not return JSON that passed validation."""


@dataclass(frozen=True)
class AIProfile:
    """One provider configuration. The key is never logged or serialised."""

    name: str
    base_url: str
    api_key: str
    model: str
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    max_retries: int = DEFAULT_MAX_RETRIES
    label: str = "primary"

    def describe(self) -> Dict[str, Any]:
        host = ""
        try:
            host = urlparse(self.base_url).netloc
        except Exception:
            host = ""
        return {
            "name": self.name,
            "label": self.label,
            "model": self.model,
            "host": host,
            "timeout_seconds": self.timeout_seconds,
            "max_retries": self.max_retries,
        }


@dataclass
class AIUsage:
    """Process-local counters. No prompt or response text is stored."""

    calls: int = 0
    failures: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    by_model: Dict[str, int] = field(default_factory=dict)

    def snapshot(self) -> Dict[str, Any]:
        return {
            "calls": self.calls,
            "failures": self.failures,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "by_model": dict(self.by_model),
        }


def strip_markdown_fences(value: str) -> str:
    """Remove an outer Markdown code fence without touching inner text."""
    cleaned = str(value or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else ""
        cleaned = re.sub(r"```$", "", cleaned.strip()).strip()
    return cleaned


def _env_float(env: Dict[str, str], name: str, default: float, minimum: float, maximum: float) -> float:
    try:
        value = float(env.get(name, default))
    except (TypeError, ValueError):
        return default
    return min(maximum, max(minimum, value))


def _env_int(env: Dict[str, str], name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(env.get(name, default))
    except (TypeError, ValueError):
        return default
    return min(maximum, max(minimum, value))


def build_profiles(environ: Optional[Dict[str, str]] = None) -> List[AIProfile]:
    """Resolve provider profiles from the environment, primary first.

    Precedence is unchanged from the previous inline configuration:
    OpenRouter, then a custom OpenAI-compatible base URL, then OpenAI, then a
    local Ollama. One bug is fixed here: an ``OPENAI_API_KEY`` without an
    explicit base URL now reaches OpenAI instead of falling through to
    ``localhost:11434``.
    """
    env = dict(os.environ if environ is None else environ)
    timeout = _env_float(env, "AI_REQUEST_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS, 5.0, MAX_TIMEOUT_SECONDS)
    retries = _env_int(env, "AI_MAX_RETRIES", DEFAULT_MAX_RETRIES, 0, MAX_RETRIES_CAP)

    explicit_model = (env.get("AI_MODEL") or env.get("OPENAI_MODEL") or "").strip()
    openrouter_key = (env.get("OPENROUTER_API_KEY") or "").strip()
    openai_key = (env.get("OPENAI_API_KEY") or "").strip()
    custom_base = (env.get("OPENAI_BASE_URL") or "").strip()

    profiles: List[AIProfile] = []
    if openrouter_key:
        profiles.append(AIProfile(
            name="openrouter",
            base_url=custom_base or OPENROUTER_BASE_URL,
            api_key=openrouter_key,
            model=explicit_model or DEFAULT_OPENROUTER_MODEL,
            timeout_seconds=timeout,
            max_retries=retries,
        ))
    elif openai_key and custom_base:
        profiles.append(AIProfile(
            name="openai-compatible",
            base_url=custom_base,
            api_key=openai_key,
            model=explicit_model or (env.get("OLLAMA_MODEL") or DEFAULT_OLLAMA_MODEL),
            timeout_seconds=timeout,
            max_retries=retries,
        ))
    elif openai_key:
        profiles.append(AIProfile(
            name="openai",
            base_url=OPENAI_BASE_URL,
            api_key=openai_key,
            model=explicit_model or DEFAULT_OPENAI_MODEL,
            timeout_seconds=timeout,
            max_retries=retries,
        ))
    else:
        profiles.append(AIProfile(
            name="ollama",
            base_url=custom_base or OLLAMA_BASE_URL,
            api_key="ollama",
            model=explicit_model or (env.get("OLLAMA_MODEL") or DEFAULT_OLLAMA_MODEL),
            timeout_seconds=timeout,
            max_retries=retries,
        ))

    fallback_model = (env.get("AI_FALLBACK_MODEL") or "").strip()
    fallback_base = (env.get("AI_FALLBACK_BASE_URL") or "").strip()
    fallback_key = (env.get("AI_FALLBACK_API_KEY") or "").strip()
    if fallback_model and not fallback_base:
        # Same account, different model: useful when a provider has one model
        # that is fast and one that is better at structured output.
        primary = profiles[0]
        profiles.append(AIProfile(
            name=f"{primary.name}:fallback-model",
            base_url=primary.base_url,
            api_key=primary.api_key,
            model=fallback_model,
            timeout_seconds=timeout,
            max_retries=retries,
            label="fallback",
        ))
    elif fallback_model and fallback_base and fallback_key:
        profiles.append(AIProfile(
            name="fallback-provider",
            base_url=fallback_base,
            api_key=fallback_key,
            model=fallback_model,
            timeout_seconds=timeout,
            max_retries=retries,
            label="fallback",
        ))
    elif fallback_base or fallback_key:
        logger.warning(
            "AI fallback is only enabled when AI_FALLBACK_BASE_URL, AI_FALLBACK_API_KEY and "
            "AI_FALLBACK_MODEL are all set; ignoring the partial configuration."
        )

    return profiles


def create_client(profile: AIProfile) -> AsyncOpenAI:
    """Build a client whose retries are owned here, not inside the SDK."""
    connect_timeout = min(10.0, profile.timeout_seconds)
    return AsyncOpenAI(
        base_url=profile.base_url,
        api_key=profile.api_key,
        timeout=httpx.Timeout(profile.timeout_seconds, connect=connect_timeout),
        max_retries=0,
    )


def _status_code(exc: Exception) -> Optional[int]:
    for attribute in ("status_code", "status", "http_status"):
        value = getattr(exc, attribute, None)
        if isinstance(value, int):
            return value
    return None


def _is_retryable(exc: Exception) -> bool:
    name = type(exc).__name__.lower()
    if "timeout" in name or "connection" in name or "ratelimit" in name or "emptyresponse" in name:
        return True
    status = _status_code(exc)
    if status is None:
        return False
    return status in {408, 409, 425, 429} or status >= 500


def _classify(exc: Exception) -> AIError:
    name = type(exc).__name__.lower()
    status = _status_code(exc)
    if "timeout" in name:
        return AITimeoutError("The AI model timed out. Please try again.")
    if "authentication" in name or "permission" in name or status in {401, 403}:
        return AIAuthError("The AI provider rejected its credentials or the model.")
    if "ratelimit" in name or status == 429:
        return AIRateLimitError("The AI provider is busy. Please try again shortly.")
    if isinstance(exc, AIEmptyResponseError):
        return exc
    return AIUnavailableError("The AI model is temporarily unavailable. Please try again later.")


class AIProvider:
    """Run one request across the configured profiles with bounded retries."""

    def __init__(
        self,
        profiles: List[AIProfile],
        *,
        primary_client: Optional[Any] = None,
        clients: Optional[List[Any]] = None,
        backoff_seconds: Optional[float] = None,
        sleep: Callable[[float], Any] = asyncio.sleep,
    ):
        self.profiles = list(profiles or [])
        self._clients: List[Any] = list(clients or [])
        if primary_client is not None and not self._clients:
            self._clients.append(primary_client)
        self.backoff_seconds = (
            _env_float(os.environ, "AI_RETRY_BACKOFF_SECONDS", DEFAULT_BACKOFF_SECONDS, 0.0, MAX_BACKOFF_SECONDS)
            if backoff_seconds is None
            else max(0.0, backoff_seconds)
        )
        self._sleep = sleep
        self.usage = AIUsage()

    # ------------------------------------------------------------------ setup
    def _client_for(self, index: int) -> Any:
        while len(self._clients) <= index:
            self._clients.append(create_client(self.profiles[len(self._clients)]))
        return self._clients[index]

    def describe(self) -> Dict[str, Any]:
        return {
            "configured": bool(self.profiles),
            "profiles": [profile.describe() for profile in self.profiles],
            "usage": self.usage.snapshot(),
        }

    # -------------------------------------------------------------- generation
    async def generate(self, system: str, prompt: str, model: Optional[str] = None) -> str:
        if not self.profiles:
            raise AINotConfiguredError("No AI provider is configured.")

        errors: List[AIError] = []
        attempts_total = 0
        for index, profile in enumerate(self.profiles):
            client = self._client_for(index)
            for attempt in range(profile.max_retries + 1):
                attempts_total += 1
                try:
                    response = await client.chat.completions.create(
                        model=model or profile.model,
                        messages=[
                            {"role": "system", "content": system},
                            {"role": "user", "content": prompt},
                        ],
                    )
                    content = ""
                    if getattr(response, "choices", None):
                        content = response.choices[0].message.content or ""
                    content = content.strip()
                    if not content:
                        raise AIEmptyResponseError("The AI model returned an empty response.")
                    self._record_usage(profile, model or profile.model, response)
                    return content
                except Exception as exc:
                    mapped = _classify(exc)
                    errors.append(mapped)
                    self.usage.failures += 1
                    logger.warning(
                        "AI request failed (profile=%s attempt=%s status=%s type=%s%s).",
                        profile.name,
                        attempt + 1,
                        _status_code(exc),
                        type(exc).__name__,
                        "" if _is_retryable(exc) else " non_retryable",
                    )
                    if not _is_retryable(exc) or attempt >= profile.max_retries:
                        break
                    delay = min(MAX_BACKOFF_SECONDS, self.backoff_seconds * (2 ** attempt))
                    if delay > 0:
                        await self._sleep(delay)

        last = errors[-1] if errors else AIUnavailableError("The AI model is unavailable.")
        logger.warning(
            "AI request exhausted %s attempt(s) across %s profile(s); last error=%s.",
            attempts_total,
            len(self.profiles),
            type(last).__name__,
        )
        raise last

    async def stream(self, system: str, prompt: str, model: Optional[str] = None):
        """Open a stream with retries, then yield text chunks.

        A failure after the first chunk is not retried: replaying text would
        duplicate part of the answer. The caller decides how to report it.
        """
        if not self.profiles:
            raise AINotConfiguredError("No AI provider is configured.")

        last_error: Optional[AIError] = None
        for index, profile in enumerate(self.profiles):
            client = self._client_for(index)
            for attempt in range(profile.max_retries + 1):
                yielded_any = False
                try:
                    stream = await client.chat.completions.create(
                        model=model or profile.model,
                        messages=[
                            {"role": "system", "content": system},
                            {"role": "user", "content": prompt},
                        ],
                        stream=True,
                    )
                    async for chunk in stream:
                        choices = getattr(chunk, "choices", None) or []
                        delta = choices[0].delta.content if choices and getattr(choices[0], "delta", None) else None
                        if delta:
                            yielded_any = True
                            yield delta
                    return
                except Exception as exc:
                    last_error = _classify(exc)
                    logger.warning(
                        "AI stream failed (profile=%s attempt=%s status=%s type=%s).",
                        profile.name,
                        attempt + 1,
                        _status_code(exc),
                        type(exc).__name__,
                    )
                    # Once text reached the student, a retry would duplicate it.
                    if yielded_any or not _is_retryable(exc) or attempt >= profile.max_retries:
                        raise last_error from exc
                    delay = min(MAX_BACKOFF_SECONDS, self.backoff_seconds * (2 ** attempt))
                    if delay > 0:
                        await self._sleep(delay)
        raise last_error or AIUnavailableError("The AI model is unavailable.")

    # -------------------------------------------------------------------- JSON
    async def generate_json(
        self,
        system: str,
        prompt: str,
        *,
        validator: Optional[Callable[[Any], Any]] = None,
        max_repairs: int = 1,
        model: Optional[str] = None,
    ) -> Any:
        """Generate JSON, parsing and validating it, then repair once if needed."""
        raw = await self.generate(system, prompt, model=model)
        last_error: Optional[Exception] = None
        repairs = max(0, min(2, int(max_repairs)))

        for attempt in range(repairs + 1):
            try:
                data = json.loads(strip_markdown_fences(raw))
                if validator is not None:
                    validator(data)
                return data
            except Exception as exc:  # parse or validation error
                last_error = exc
                if attempt >= repairs:
                    break
                repair_prompt = (
                    f"{prompt}\n\n"
                    "Your previous answer could not be used. Error: "
                    f"{str(exc)[:300]}\n"
                    "Return ONLY the corrected JSON object. No markdown fences, no commentary."
                )
                logger.warning(
                    "AI JSON response rejected (%s); requesting one repair.", type(exc).__name__
                )
                raw = await self.generate(system, repair_prompt, model=model)

        raise AIInvalidJSONError(
            f"The AI returned invalid JSON after {repairs + 1} attempt(s): {last_error}"
        )

    # ------------------------------------------------------------------ usage
    def _record_usage(self, profile: AIProfile, model: str, response: Any) -> None:
        self.usage.calls += 1
        self.usage.by_model[model] = self.usage.by_model.get(model, 0) + 1
        usage = getattr(response, "usage", None)
        if usage is None:
            return
        prompt_tokens = getattr(usage, "prompt_tokens", None)
        completion_tokens = getattr(usage, "completion_tokens", None)
        if isinstance(prompt_tokens, int) and prompt_tokens > 0:
            self.usage.prompt_tokens += prompt_tokens
        if isinstance(completion_tokens, int) and completion_tokens > 0:
            self.usage.completion_tokens += completion_tokens


def monotonic() -> float:
    """Small indirection so tests can reason about elapsed time if needed."""
    return time.monotonic()
