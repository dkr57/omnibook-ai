"""Gateway-facing re-export of the shared rate limiter.

Canonical implementation: ``app.rate_limiter`` (3s default interval).
"""

from __future__ import annotations

from app.rate_limiter import RateLimiter, default_rate_limiter

__all__ = ["RateLimiter", "default_rate_limiter", "get_shared_rate_limiter", "reset_shared_rate_limiter"]


def get_shared_rate_limiter(min_interval_sec: float | None = None) -> RateLimiter:
    """Return the process-wide limiter, optionally rebuilding with a new interval."""
    if min_interval_sec is not None and min_interval_sec != default_rate_limiter.interval_sec:
        # Tests may request a custom interval; return a fresh limiter instance.
        return RateLimiter(interval_sec=min_interval_sec)
    return default_rate_limiter


def reset_shared_rate_limiter() -> None:
    """Reset the default limiter's last-acquire timestamp (test helper)."""
    default_rate_limiter._last_acquire_at = 0.0  # noqa: SLF001
