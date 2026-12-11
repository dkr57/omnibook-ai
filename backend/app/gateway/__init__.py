"""Cloud model gateway — LLM, image, vision QA, rate limiter, factory.

Zero local model weights. Text-first: image methods must only be called after
chapter text is APPROVED. Shared spacing uses ``app.rate_limiter.default_rate_limiter``.
"""

from app.gateway.factory import (
    GatewayBundle,
    create_gateway,
    create_image_provider,
    create_llm_provider,
    create_vision_provider,
)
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
    extract_json_object,
)
from app.gateway.rate_limiter import (
    get_shared_rate_limiter,
    reset_shared_rate_limiter,
)
from app.gateway.vision import (
    GeminiVisionQAStub,
    MockVisionQAProvider,
    VisionQAProvider,
    VisionQAResult,
)
from app.rate_limiter import RateLimiter, default_rate_limiter

__all__ = [
    "GatewayBundle",
    "LLMProvider",
    "MockLLMProvider",
    "GeminiLLMProvider",
    "OpenAICompatibleLLMProvider",
    "ImageGenerationProvider",
    "MockImageProvider",
    "PollinationsImageProvider",
    "CloudImageProviderStub",
    "VisionQAProvider",
    "MockVisionQAProvider",
    "GeminiVisionQAStub",
    "VisionQAResult",
    "RateLimiter",
    "default_rate_limiter",
    "get_shared_rate_limiter",
    "reset_shared_rate_limiter",
    "create_gateway",
    "create_llm_provider",
    "create_image_provider",
    "create_vision_provider",
    "extract_json_object",
]
