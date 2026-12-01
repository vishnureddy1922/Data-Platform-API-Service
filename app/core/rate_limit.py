"""Rate limiting (slowapi). Redis backed when REDIS_URL is set, so limits hold across replicas."""

from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import settings

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[settings.default_rate_limit],
    storage_uri=settings.redis_url or "memory://",
    enabled=settings.rate_limit_enabled,
    headers_enabled=True,
)
