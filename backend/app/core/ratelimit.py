from __future__ import annotations

import time
from functools import wraps

from fastapi import HTTPException, Request, status

from app.core.config import settings

try:
    import redis

    _redis = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1)
except Exception:  # pragma: no cover - redis optional at import time
    _redis = None


def rate_limit(key: str, limit: int, window_seconds: int) -> None:
    """Fixed-window Redis rate limit. Fails open if Redis is unavailable."""
    if _redis is None:
        return
    try:
        bucket = f"rl:{key}:{int(time.time() // window_seconds)}"
        count = _redis.incr(bucket)
        if count == 1:
            _redis.expire(bucket, window_seconds + 1)
        if count > limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please try again later.",
            )
    except HTTPException:
        raise
    except Exception:
        return


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
