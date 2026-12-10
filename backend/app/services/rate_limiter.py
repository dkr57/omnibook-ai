"""Re-export — canonical rate limiter lives at `app.rate_limiter`."""

from app.rate_limiter import RateLimiter, default_rate_limiter

__all__ = ["RateLimiter", "default_rate_limiter"]
