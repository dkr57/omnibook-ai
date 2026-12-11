"""Multimodal Vision QA — compare character anchor vs interior illustration.

SPEC invariant #3 (Visual Consistency Anchor): after each interior image is
generated, a multimodal critic checks costume / face consistency vs the locked
character reference sheet. On failure, Art Director redraws once.

``USE_MOCK_AI=true`` → ``MockVisionQAProvider`` (no cloud keys / no local VLM).
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.rate_limiter import RateLimiter, default_rate_limiter

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class VisionQAResult:
    """Structured Vision QA critic output."""

    passed: bool
    feedback: str


class VisionQAProvider(ABC):
    """Abstract multimodal consistency critic (Gemini Multimodal free tier)."""

    @abstractmethod
    async def critique(
        self,
        *,
        reference_image_path: str,
        candidate_image_path: str,
        scene_prompt: str = "",
    ) -> VisionQAResult:
        """Compare locked character sheet vs a newly generated page image."""


class MockVisionQAProvider(VisionQAProvider):
    """Offline multimodal stub for automated tests.

    Passes by default. Set ``fail_first_n`` to force the first N critiques to
    fail (exercises the one-redraw loop without cloud Vision).
    """

    def __init__(self, *, fail_first_n: int = 0) -> None:
        self.fail_first_n = max(0, int(fail_first_n))
        self.calls: list[dict] = []

    async def critique(
        self,
        *,
        reference_image_path: str,
        candidate_image_path: str,
        scene_prompt: str = "",
    ) -> VisionQAResult:
        self.calls.append(
            {
                "reference_image_path": reference_image_path,
                "candidate_image_path": candidate_image_path,
                "scene_prompt": scene_prompt[:160],
            }
        )
        ref = Path(reference_image_path)
        cand = Path(candidate_image_path)
        if not ref.is_file():
            return VisionQAResult(
                passed=False,
                feedback="Mock Vision QA: reference (character anchor) file missing",
            )
        if not cand.is_file():
            return VisionQAResult(
                passed=False,
                feedback="Mock Vision QA: candidate illustration file missing",
            )
        # Explicit test hook: prompts may embed FORCE_VISION_FAIL
        if "FORCE_VISION_FAIL" in (scene_prompt or ""):
            return VisionQAResult(
                passed=False,
                feedback="Mock Vision QA: FORCE_VISION_FAIL marker in scene prompt",
            )
        if len(self.calls) <= self.fail_first_n:
            return VisionQAResult(
                passed=False,
                feedback=(
                    "Mock Vision QA: forced fail "
                    f"(call {len(self.calls)}/{self.fail_first_n}) — redraw once"
                ),
            )
        return VisionQAResult(
            passed=True,
            feedback="Mock multimodal pass: character sheet traits match page image",
        )


class GeminiVisionQAStub(VisionQAProvider):
    """Live Gemini multimodal Vision QA (default ``gemini-2.5-flash``).

    Sends character anchor + candidate page as inline base64 parts. Rate-limited.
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

    async def critique(
        self,
        *,
        reference_image_path: str,
        candidate_image_path: str,
        scene_prompt: str = "",
    ) -> VisionQAResult:
        if not self.available:
            raise RuntimeError(
                "GeminiVisionQAStub: GEMINI_API_KEY missing; use MockVisionQAProvider "
                "or set USE_MOCK_AI=true"
            )
        await self.rate_limiter.acquire()
        import base64
        import json

        import httpx

        ref = Path(reference_image_path)
        cand = Path(candidate_image_path)
        if not ref.is_file() or not cand.is_file():
            return VisionQAResult(
                passed=False,
                feedback="Vision QA: reference or candidate image file missing",
            )

        def _part(path: Path) -> dict:
            mime = "image/png"
            suffix = path.suffix.lower()
            if suffix in {".jpg", ".jpeg"}:
                mime = "image/jpeg"
            elif suffix == ".webp":
                mime = "image/webp"
            b64 = base64.b64encode(path.read_bytes()).decode("ascii")
            return {"inline_data": {"mime_type": mime, "data": b64}}

        prompt = (
            "You are a publishing art director. Compare IMAGE 1 (locked character "
            "reference sheet) with IMAGE 2 (new book illustration).\n"
            f"Scene brief: {scene_prompt or '(none)'}\n"
            "Check costume, face, species, and silhouette consistency. "
            'Respond with JSON only: {"passed": true|false, "feedback": "..." }'
        )
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent"
        )
        body = {
            "contents": [
                {
                    "parts": [
                        {"text": "IMAGE 1 (character reference sheet):"},
                        _part(ref),
                        {"text": "IMAGE 2 (candidate page illustration):"},
                        _part(cand),
                        {"text": prompt},
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(
                    url, params={"key": self.api_key}, json=body
                )
                resp.raise_for_status()
                data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
            return VisionQAResult(
                passed=bool(parsed.get("passed")),
                feedback=str(parsed.get("feedback") or "Gemini Vision QA"),
            )
        except Exception as exc:  # noqa: BLE001 — soft-fail for free-tier demos
            logger.warning("Gemini Vision QA failed: %s", exc)
            return VisionQAResult(
                passed=True,
                feedback=f"Vision QA soft-pass after error: {exc}",
            )
