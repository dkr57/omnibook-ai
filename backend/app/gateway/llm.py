"""Cloud LLM providers — Gemini free tier + OpenAI-compatible backup + Mock.

Zero local model weights. All structured outputs via ``generate_json``.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Any, Optional

from app.gateway.fixtures import fixture_for
from app.rate_limiter import RateLimiter, default_rate_limiter

logger = logging.getLogger(__name__)

# Free-tier Gemini: retry transient 429/5xx without hammering RPM.
_GEMINI_MAX_ATTEMPTS = 3
_GEMINI_RETRY_BASE_SEC = 1.5

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)


def extract_json_object(text: str) -> dict[str, Any]:
    """Best-effort parse of a JSON object from model text."""
    text = text.strip()
    fence = _JSON_FENCE_RE.search(text)
    if fence:
        text = fence.group(1).strip()
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        data = json.loads(text[start : end + 1])
        if isinstance(data, dict):
            return data
    raise ValueError("Model response did not contain a JSON object")


class LLMProvider(ABC):
    """Abstract text / JSON generation gateway."""

    @abstractmethod
    async def generate_json(
        self,
        prompt: str,
        *,
        schema_name: Optional[str] = None,
        temperature: float = 0.4,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Run ``prompt`` and return a parsed JSON object.

        ``schema_name`` hints the expected shape (outline / chapter / pedagogy /
        character / scene / picture_book_qa / router) so Mock fixtures and
        future schema validators can branch safely.
        """


class MockLLMProvider(LLMProvider):
    """Offline fixtures shaped for outline/chapter/pedagogy/character/scene."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def generate_json(
        self,
        prompt: str,
        *,
        schema_name: Optional[str] = None,
        temperature: float = 0.4,
        **kwargs: Any,
    ) -> dict[str, Any]:
        kind = schema_name or _infer_schema_name(prompt)
        self.calls.append(
            {
                "schema_name": kind,
                "temperature": temperature,
                "prompt_preview": prompt[:120],
                **kwargs,
            }
        )
        return fixture_for(kind, prompt=prompt, **kwargs)


def _infer_schema_name(prompt: str) -> str:
    lower = prompt.lower()
    if "parent–child" in lower or "parent-child" in lower or "parent_prompt" in lower:
        return "picture_book_qa"
    if "character reference sheet" in lower or "turnaround" in lower:
        return "character"
    if "needs_illustration" in lower and "storyboard" in lower:
        return "scene"
    if "vocab_cards" in lower or "true_false_not_given" in lower:
        return "pedagogy"
    if "rolling" in lower or "summary_for_next_chapter" in lower or "blocks" in lower and "chapter" in lower:
        return "chapter"
    if "world_building_bible" in lower or "assigned_vocab" in lower:
        return "outline"
    if "render_mode" in lower and "router" in lower:
        return "router"
    return "outline"


class GeminiLLMProvider(LLMProvider):
    """Google Gemini free-tier stub.

    Reads ``GEMINI_API_KEY``. If the key is missing, ``generate_json`` raises
    ``RuntimeError`` (callers / factory should prefer Mock). When the key is
    present, makes a best-effort HTTP call; network failures are not silently
    swallowed.
    """

    def __init__(
        self,
        api_key: str,
        *,
        model: str = "gemini-2.5-flash",
        rate_limiter: Optional[RateLimiter] = None,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.model = model
        self.rate_limiter = rate_limiter or default_rate_limiter

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    async def generate_json(
        self,
        prompt: str,
        *,
        schema_name: Optional[str] = None,
        temperature: float = 0.4,
        **kwargs: Any,
    ) -> dict[str, Any]:
        if not self.available:
            raise RuntimeError(
                "GeminiLLMProvider: GEMINI_API_KEY is missing; use MockLLMProvider "
                "or set USE_MOCK_AI=true"
            )
        # Lazy import so environments without httpx still load the module.
        import httpx

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent"
        )
        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json",
            },
        }
        last_exc: Exception | None = None
        for attempt in range(1, _GEMINI_MAX_ATTEMPTS + 1):
            await self.rate_limiter.acquire()
            try:
                async with httpx.AsyncClient(timeout=60.0) as client:
                    resp = await client.post(
                        url,
                        params={"key": self.api_key},
                        json=body,
                    )
                    if resp.status_code in {429, 500, 502, 503, 504}:
                        raise httpx.HTTPStatusError(
                            f"Gemini transient {resp.status_code}",
                            request=resp.request,
                            response=resp,
                        )
                    resp.raise_for_status()
                    data = resp.json()
                try:
                    text = data["candidates"][0]["content"]["parts"][0]["text"]
                except (KeyError, IndexError, TypeError) as exc:
                    raise RuntimeError(
                        f"Unexpected Gemini response shape: {data!r}"
                    ) from exc
                return extract_json_object(text)
            except Exception as exc:  # noqa: BLE001 — retry then raise
                last_exc = exc
                if attempt >= _GEMINI_MAX_ATTEMPTS:
                    break
                delay = _GEMINI_RETRY_BASE_SEC * attempt
                logger.warning(
                    "Gemini attempt %s/%s failed (%s); retry in %.1fs",
                    attempt,
                    _GEMINI_MAX_ATTEMPTS,
                    exc,
                    delay,
                )
                await asyncio.sleep(delay)
        assert last_exc is not None
        raise last_exc


class OpenAICompatibleLLMProvider(LLMProvider):
    """Backup OpenAI-compatible chat completions stub (Groq / SiliconFlow / etc.).

    Safely no-ops into an error when ``api_key`` is empty so factory / tests
    can skip live calls without importing vendor SDKs.
    """

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4o-mini",
        rate_limiter: Optional[RateLimiter] = None,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.rate_limiter = rate_limiter or default_rate_limiter

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    async def generate_json(
        self,
        prompt: str,
        *,
        schema_name: Optional[str] = None,
        temperature: float = 0.4,
        **kwargs: Any,
    ) -> dict[str, Any]:
        if not self.available:
            raise RuntimeError(
                "OpenAICompatibleLLMProvider: API key missing; use MockLLMProvider "
                "or set USE_MOCK_AI=true"
            )
        await self.rate_limiter.acquire()
        import httpx

        url = f"{self.base_url}/chat/completions"
        body = {
            "model": self.model,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": "Respond with valid JSON only. No markdown fences.",
                },
                {"role": "user", "content": prompt},
            ],
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, headers=headers, json=body)
            resp.raise_for_status()
            data = resp.json()
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(f"Unexpected OpenAI-compatible response: {data!r}") from exc
        return extract_json_object(text)
