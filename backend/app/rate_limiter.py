"""Token-bucket / interval rate limiter stub for free-tier cloud APIs.

Default interval is 3s (SPEC §2). Wire into `app.gateway` providers in later
milestones; Milestone 1 ships the module so callers can `await acquire()`.
"""

from __future__ import annotations

import asyncio
import time
from typing import Optional

from app.config import get_settings


class RateLimiter:
    """Simple async spacing gate: at most one acquire per `interval_sec`.

    Not a full multi-token bucket yet — enough to serialize free-tier calls.
    """

    def __init__(self, interval_sec: Optional[float] = None) -> None:
        settings = get_settings()
        self.interval_sec = (
            settings.rate_limit_interval_sec if interval_sec is None else interval_sec
        )
        self._lock = asyncio.Lock()
        self._last_acquire_at: float = 0.0

    async def acquire(self) -> None:
        """Block until the minimum interval since the previous acquire has elapsed."""
        async with self._lock:
            now = time.monotonic()
            wait = self.interval_sec - (now - self._last_acquire_at)
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_acquire_at = time.monotonic()

    async def __aenter__(self) -> "RateLimiter":
        await self.acquire()
        return self

    async def __aexit__(self, *exc: object) -> None:
        return None


# Process-wide default limiter for cloud gateway calls
default_rate_limiter = RateLimiter()
