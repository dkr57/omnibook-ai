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


class PollinationsImageProvider(ImageGenerationProvider):
    """Zero-key cloud image generation via ``image.pollinations.ai``.

    Cross-page consistency:
      1. Fixed ``character_seed`` per book (Pollinations ``seed=`` query)
      2. Locked character appearance prepended to every prompt head
    """

    BASE_URL = "https://image.pollinations.ai/prompt"

    def __init__(
        self,
        *,
        rate_limiter: Optional[RateLimiter] = None,
        width: int = 1024,
        height: int = 1024,
    ) -> None:
        self.rate_limiter = rate_limiter or default_rate_limiter
        self.width = width
        self.height = height
        self.calls: list[dict] = []

    async def generate(
        self,
        prompt: str,
        *,
        negative_prompt: str = "",
        reference_image_path: Optional[str] = None,
        **kwargs,
    ) -> bytes:
        """Must only be called after text APPROVED; rate-limited (~3s)."""
        await self.rate_limiter.acquire()
        from urllib.parse import quote

        import httpx

        character_lock = (
            kwargs.get("character_lock")
            or kwargs.get("character_description")
            or ""
        )
        seed = kwargs.get("character_seed")
        if seed is None:
            seed = kwargs.get("seed")
        try:
            seed_int = int(seed) if seed is not None else 42
        except (TypeError, ValueError):
            seed_int = 42

        # Force character lock at the HEAD of the prompt (SPEC visual consistency)
        head_parts: list[str] = []
        if character_lock:
            head_parts.append(
                f"Character Anchor (locked appearance): {str(character_lock).strip()}"
            )
        if reference_image_path:
            head_parts.append(
                "Match the locked character reference sheet silhouette, costume, and face"
            )
        head = ". ".join(head_parts)
        body = prompt.strip()
        if negative_prompt:
            body = f"{body}. Avoid: {negative_prompt}"
        full_prompt = f"{head}. Scene: {body}" if head else body

        url = (
            f"{self.BASE_URL}/{quote(full_prompt, safe='')}"
            f"?width={self.width}&height={self.height}"
            f"&nologo=true&enhance=true&seed={seed_int}"
        )
        self.calls.append(
            {
                "prompt": full_prompt[:240],
                "character_seed": seed_int,
                "reference_image_path": reference_image_path,
                "url_preview": url[:180],
            }
        )
        async with httpx.AsyncClient(timeout=90.0, follow_redirects=True) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            data = resp.content
        if not data or len(data) < 64:
            raise RuntimeError("Pollinations returned empty/invalid image bytes")
        return data


class CloudImageProviderStub(ImageGenerationProvider):
    """Paid-key cloud image path (Fal / Replicate) with Pollinations fallback.

    When ``IMAGE_API_KEY`` is set we attempt the paid provider; on
    ``NotImplementedError`` / network failure we fall back to key-free
    Pollinations so zero-cost demos still produce real images.
    """

    def __init__(
        self,
        api_key: str,
        *,
        rate_limiter: Optional[RateLimiter] = None,
        fallback: Optional[ImageGenerationProvider] = None,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.rate_limiter = rate_limiter or default_rate_limiter
        self.fallback = fallback or PollinationsImageProvider(
            rate_limiter=self.rate_limiter
        )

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
            return await self.fallback.generate(
                prompt,
                negative_prompt=negative_prompt,
                reference_image_path=reference_image_path,
                **kwargs,
            )
        await self.rate_limiter.acquire()
        # Paid Flux / Fal / Replicate wiring still optional — fall through.
        logger.info(
            "IMAGE_API_KEY present but paid provider not wired; "
            "falling back to PollinationsImageProvider"
        )
        return await self.fallback.generate(
            prompt,
            negative_prompt=negative_prompt,
            reference_image_path=reference_image_path,
            **kwargs,
        )
