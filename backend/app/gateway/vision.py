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
    """Live Gemini multimodal stub gated on ``GEMINI_API_KEY``.

    Concrete multipart image upload lands when keys are present; without a key
    the factory falls back to Mock. Always rate-limited.
    """

    def __init__(
        self,
        api_key: str,
        *,
        model: str = "gemini-2.0-flash",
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
        # Live multimodal wiring: compare two local image files via Gemini.
        # Until keys + multipart upload are production-ready, refuse so Mock
        # remains the default automation path (SPEC zero-local-model).
        raise NotImplementedError(
            "Gemini multimodal Vision QA not wired for live keys yet. "
            "Use USE_MOCK_AI=true."
        )
