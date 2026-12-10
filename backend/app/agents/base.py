"""Shared agent base — injects LLM / image / vision providers from the gateway."""

from __future__ import annotations

from typing import Optional

from app.gateway import (
    GatewayBundle,
    ImageGenerationProvider,
    LLMProvider,
    VisionQAProvider,
    create_gateway,
)


class GatewayBackedAgent:
    """Mixin/base that resolves providers once (respects USE_MOCK_AI)."""

    def __init__(
        self,
        *,
        llm: Optional[LLMProvider] = None,
        image: Optional[ImageGenerationProvider] = None,
        vision: Optional[VisionQAProvider] = None,
        gateway: Optional[GatewayBundle] = None,
    ) -> None:
        if gateway is None and (llm is None or image is None or vision is None):
            gateway = create_gateway()
        self.gateway = gateway
        self.llm: LLMProvider = llm or (gateway.llm if gateway else create_gateway().llm)
        self.image: ImageGenerationProvider = image or (
            gateway.image if gateway else create_gateway().image
        )
        self.vision: VisionQAProvider = vision or (
            gateway.vision if gateway else create_gateway().vision
        )
