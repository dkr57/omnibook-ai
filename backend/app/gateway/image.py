"""Image generation providers — text-first pipeline only.

IMPORTANT: Callers MUST only invoke image methods after all chapter text is
``APPROVED`` (SPEC invariant: 文先图后). Character-anchor generation is the
sole exception that may run after the text loop completes, still never during
draft chapter writing.
"""

from __future__ import annotations

import hashlib
import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional, Union

from app.rate_limiter import RateLimiter, default_rate_limiter

logger = logging.getLogger(__name__)

# Minimal valid 1×1 PNG (transparent)
_PLACEHOLDER_PNG = bytes(
    [
        0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A,
        0x00, 0x00, 0x00, 0x0D, 0x49, 0x48, 0x44, 0x52,
        0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01,
        0x08, 0x06, 0x00, 0x00, 0x00, 0x1F, 0x15, 0xC4,
        0x89, 0x00, 0x00, 0x00, 0x0A, 0x49, 0x44, 0x41,
        0x54, 0x78, 0x9C, 0x63, 0x00, 0x01, 0x00, 0x00,
        0x05, 0x00, 0x01, 0x0D, 0x0A, 0x2D, 0xB4, 0x00,
        0x00, 0x00, 0x00, 0x49, 0x45, 0x4E, 0x44, 0xAE,
        0x42, 0x60, 0x82,
    ]
)


def _unique_placeholder_png(
    prompt: str,
    *,
    negative_prompt: str = "",
    reference_image_path: Optional[str] = None,
    salt: str = "",
) -> bytes:
    """Valid PNG + content-addressed trailer so redraws change file hashes."""
    digest = hashlib.sha256(
        f"{prompt}|{negative_prompt}|{reference_image_path or ''}|{salt}".encode(
            "utf-8"
        )
    ).digest()
    return _PLACEHOLDER_PNG + digest


class ImageGenerationProvider(ABC):
    """Abstract cloud image generator (Flux / Fal / Replicate / etc.).

    Text-first contract
    -------------------
    ``generate`` / ``generate_to_path`` MUST only be called after manuscript
    text for the relevant scope is APPROVED. Passing a ``reference_image_path``
    (character sheet) is required for interior illustrations after the anchor
    is locked.
    """

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        *,
        negative_prompt: str = "",
        reference_image_path: Optional[str] = None,
        **kwargs,
    ) -> bytes:
        """Return raw image bytes.

        Must only be called after text APPROVED (character sheet after text
        loop; interior art after character anchor locked).
        """

    async def generate_to_path(
        self,
        prompt: str,
        output_path: Union[str, Path],
        *,
        negative_prompt: str = "",
        reference_image_path: Optional[str] = None,
        **kwargs,
    ) -> str:
        """Generate and write bytes to ``output_path``; return the path string.

        Must only be called after text APPROVED.
        """
        data = await self.generate(
            prompt,
            negative_prompt=negative_prompt,
            reference_image_path=reference_image_path,
            **kwargs,
        )
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return str(path)


class MockImageProvider(ImageGenerationProvider):
    """Placeholder PNG bytes / paths for offline tests (no cloud keys).

    Bytes are content-addressed from prompt + reference so partial redraw
    changes the target file hash without touching sibling assets. Rate
    limiting is optional — default Mock skips the 3s sleep for CI speed;
    pass ``rate_limiter`` to exercise the free-tier spacing gate.
    """

    def __init__(
        self,
        *,
        placeholder_bytes: Optional[bytes] = None,
        rate_limiter: Optional[RateLimiter] = None,
        unique_bytes: bool = True,
    ) -> None:
        self.placeholder_bytes = placeholder_bytes
        self.rate_limiter = rate_limiter
        self.unique_bytes = unique_bytes
        self.calls: list[dict] = []
        self._call_index = 0

    async def generate(
        self,
        prompt: str,
        *,
        negative_prompt: str = "",
        reference_image_path: Optional[str] = None,
        **kwargs,
    ) -> bytes:
        """Return placeholder PNG. Must only be called after text APPROVED."""
        if self.rate_limiter is not None:
            await self.rate_limiter.acquire()
        self._call_index += 1
        self.calls.append(
            {
                "prompt": prompt,
                "negative_prompt": negative_prompt,
                "reference_image_path": reference_image_path,
                **kwargs,
            }
        )
        if self.placeholder_bytes is not None:
            return self.placeholder_bytes
        if self.unique_bytes:
            return _unique_placeholder_png(
                prompt,
                negative_prompt=negative_prompt,
                reference_image_path=reference_image_path,
                salt=str(kwargs.get("redraw_salt") or self._call_index),
            )
        return _PLACEHOLDER_PNG


class CloudImageProviderStub(ImageGenerationProvider):
    """Live cloud image stub gated on ``IMAGE_API_KEY`` + ~3s rate limiter.

    When the key is missing, raises so factory can fall back to Mock.
    Reference-image path is accepted for Visual Consistency Anchor (SPEC #3).
    Concrete Flux/Fal/Replicate download wiring stays behind the key gate;
    with ``USE_MOCK_AI=true`` (default) automation never hits this path.
    """

    def __init__(
        self,
        api_key: str,
        *,
        rate_limiter: Optional[RateLimiter] = None,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.rate_limiter = rate_limiter or default_rate_limiter

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    async def generate(
        self,
        prompt: str,
        *,
        negative_prompt: str = "",
        reference_image_path: Optional[str] = None,
        **kwargs,
    ) -> bytes:
        """Must only be called after text APPROVED; rate-limited (~3s)."""
        if not self.available:
            raise RuntimeError(
                "CloudImageProviderStub: IMAGE_API_KEY missing; use MockImageProvider "
                "or set USE_MOCK_AI=true"
            )
        await self.rate_limiter.acquire()
        # Live Flux / Fal / Replicate / Workers AI + reference image download.
        # Free-tier automation uses MockImageProvider; refuse rather than
        # inventing unpaid cloud calls without an explicit provider URL.
        _ = (prompt, negative_prompt, reference_image_path, kwargs)
        raise NotImplementedError(
            "Cloud image API requires provider-specific wiring + IMAGE_API_KEY. "
            "Use USE_MOCK_AI=true for Milestone 3 automation."
        )
