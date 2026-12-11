"""Provider factory respecting ``USE_MOCK_AI`` and available API keys."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

from app.config import Settings, get_settings
from app.gateway.image import (
    CloudImageProviderStub,
    ImageGenerationProvider,
    MockImageProvider,
    PollinationsImageProvider,
)
from app.gateway.llm import (
    GeminiLLMProvider,
    LLMProvider,
    MockLLMProvider,
    OpenAICompatibleLLMProvider,
)
from app.gateway.rate_limiter import get_shared_rate_limiter
from app.gateway.vision import (
    GeminiVisionQAStub,
    MockVisionQAProvider,
    VisionQAProvider,
)
from app.rate_limiter import RateLimiter, default_rate_limiter

logger = logging.getLogger(__name__)


@dataclass
class GatewayBundle:
    """Resolved LLM + image + vision providers for a process / request scope."""

    llm: LLMProvider
    image: ImageGenerationProvider
    vision: VisionQAProvider
    rate_limiter: RateLimiter
    use_mock: bool


def create_llm_provider(
    settings: Optional[Settings] = None,
    *,
    rate_limiter: Optional[RateLimiter] = None,
) -> LLMProvider:
    """Prefer Mock when ``USE_MOCK_AI=true``; else Gemini, else OpenAI-compatible.

    If live keys are absent while mock is disabled, falls back to Mock with a
    warning so local smoke tests never hard-crash.
    """
    settings = settings or get_settings()
    limiter = rate_limiter or get_shared_rate_limiter(
        settings.rate_limit_interval_sec
    )

    if settings.use_mock_ai:
        logger.info("USE_MOCK_AI=true → MockLLMProvider")
        return MockLLMProvider()

    if settings.gemini_api_key:
        provider = GeminiLLMProvider(
            settings.gemini_api_key, rate_limiter=limiter
        )
        if provider.available:
            logger.info("Using GeminiLLMProvider")
            return provider

    openai_key = getattr(settings, "openai_api_key", "") or ""
    if openai_key:
        provider = OpenAICompatibleLLMProvider(
            openai_key, rate_limiter=limiter
        )
        if provider.available:
            logger.info("Using OpenAICompatibleLLMProvider")
            return provider

    logger.warning(
        "USE_MOCK_AI=false but no usable LLM API key; falling back to MockLLMProvider"
    )
    return MockLLMProvider()


def create_image_provider(
    settings: Optional[Settings] = None,
    *,
    rate_limiter: Optional[RateLimiter] = None,
) -> ImageGenerationProvider:
    """Prefer Mock when ``USE_MOCK_AI=true``; else cloud stub if key present.

    Mock skips the 3s sleep by default (CI). Live cloud path always rate-limits.
    """
    settings = settings or get_settings()
    limiter = rate_limiter or get_shared_rate_limiter(
        settings.rate_limit_interval_sec
    )

    if settings.use_mock_ai:
        logger.info("USE_MOCK_AI=true → MockImageProvider")
        return MockImageProvider(rate_limiter=None)

    pollinations = PollinationsImageProvider(rate_limiter=limiter)
    if settings.image_api_key:
        stub = CloudImageProviderStub(
            settings.image_api_key,
            rate_limiter=limiter,
            fallback=pollinations,
        )
        logger.info(
            "Using CloudImageProviderStub → Pollinations fallback (rate-limited ~3s)"
        )
        return stub

    logger.info(
        "USE_MOCK_AI=false, no IMAGE_API_KEY → PollinationsImageProvider (free)"
    )
    return pollinations


def create_vision_provider(
    settings: Optional[Settings] = None,
    *,
    rate_limiter: Optional[RateLimiter] = None,
) -> VisionQAProvider:
    """Prefer Mock multimodal QA when ``USE_MOCK_AI=true``."""
    settings = settings or get_settings()
    limiter = rate_limiter or get_shared_rate_limiter(
        settings.rate_limit_interval_sec
    )

    if settings.use_mock_ai:
        logger.info("USE_MOCK_AI=true → MockVisionQAProvider")
        return MockVisionQAProvider()

    if settings.gemini_api_key:
        stub = GeminiVisionQAStub(
            settings.gemini_api_key, rate_limiter=limiter
        )
        if stub.available:
            logger.info("Using GeminiVisionQAStub")
            return stub

    logger.warning(
        "USE_MOCK_AI=false but GEMINI_API_KEY missing; falling back to MockVisionQAProvider"
    )
    return MockVisionQAProvider()


def create_gateway(settings: Optional[Settings] = None) -> GatewayBundle:
    """Build the shared rate limiter + LLM + image + vision providers together."""
    settings = settings or get_settings()
    limiter = rate_limiter_for_settings(settings)
    llm = create_llm_provider(settings, rate_limiter=limiter)
    image = create_image_provider(settings, rate_limiter=limiter)
    vision = create_vision_provider(settings, rate_limiter=limiter)
    return GatewayBundle(
        llm=llm,
        image=image,
        vision=vision,
        rate_limiter=limiter,
        use_mock=settings.use_mock_ai
        or isinstance(llm, MockLLMProvider)
        or isinstance(image, MockImageProvider)
        or isinstance(vision, MockVisionQAProvider),
    )


def rate_limiter_for_settings(settings: Settings) -> RateLimiter:
    if settings.rate_limit_interval_sec == default_rate_limiter.interval_sec:
        return default_rate_limiter
    return get_shared_rate_limiter(settings.rate_limit_interval_sec)
