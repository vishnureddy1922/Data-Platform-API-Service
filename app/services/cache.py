"""Redis JSON cache that fails open.

If Redis is down or not configured, requests still succeed (straight from
the database) and a metric records the miss. Caching must never be the
reason the API returns a 500.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import redis
from prometheus_client import Counter

from app.core.config import settings

log = logging.getLogger(__name__)

CACHE_EVENTS = Counter("api_cache_events_total", "Cache lookups by result", ["result"])


class Cache:
    def __init__(self, url: str | None, ttl: int):
        self.ttl = ttl
        self._client = redis.Redis.from_url(url, socket_timeout=0.5, decode_responses=True) if url else None

    @property
    def enabled(self) -> bool:
        return self._client is not None

    def get_json(self, key: str) -> Any | None:
        if not self._client:
            return None
        try:
            raw = self._client.get(key)
        except redis.RedisError as exc:
            log.warning("cache get failed: %s", exc)
            CACHE_EVENTS.labels("error").inc()
            return None
        CACHE_EVENTS.labels("hit" if raw is not None else "miss").inc()
        return json.loads(raw) if raw is not None else None

    def set_json(self, key: str, value: Any, ttl: int | None = None) -> None:
        if not self._client:
            return
        try:
            self._client.set(key, json.dumps(value, default=str), ex=ttl or self.ttl)
        except redis.RedisError as exc:
            log.warning("cache set failed: %s", exc)

    def delete_prefix(self, prefix: str) -> int:
        if not self._client:
            return 0
        deleted = 0
        try:
            for key in self._client.scan_iter(match=f"{prefix}*", count=500):
                deleted += self._client.delete(key)
        except redis.RedisError as exc:
            log.warning("cache invalidate failed: %s", exc)
        return deleted

    def ping(self) -> bool:
        if not self._client:
            return False
        try:
            return bool(self._client.ping())
        except redis.RedisError:
            return False


cache = Cache(settings.redis_url, settings.cache_ttl_seconds)
