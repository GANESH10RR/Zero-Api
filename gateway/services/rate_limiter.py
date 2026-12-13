from dataclasses import dataclass
import logging
import math
import time

from django.conf import settings
from redis import Redis
from redis.exceptions import RedisError


logger = logging.getLogger(__name__)

_CLIENTS = {}


class TenantRateLimitConfigurationError(ValueError):
    pass


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    reset: int
    unavailable: bool = False
    fail_closed: bool = False


class TenantRateLimiter:
    LUA_INCREMENT = """
local now = redis.call('TIME')
local seconds = tonumber(now[1])
local window = tonumber(ARGV[2])
local bucket = math.floor(seconds / window)
local key = ARGV[1] .. bucket
local count = redis.call('INCR', key)
if count == 1 then
    redis.call('EXPIRE', key, window)
end
local ttl = redis.call('TTL', key)
local reset = (bucket + 1) * window
return {count, ttl, reset}
"""

    def __init__(self, redis_url=None):
        self.redis_url = redis_url or settings.REDIS_URL

    def _client(self):
        client = _CLIENTS.get(self.redis_url)
        if client is None:
            client = Redis.from_url(
                self.redis_url,
                decode_responses=True,
                socket_timeout=settings.REDIS_SOCKET_TIMEOUT_SECONDS,
                socket_connect_timeout=settings.REDIS_SOCKET_CONNECT_TIMEOUT_SECONDS,
            )
            _CLIENTS[self.redis_url] = client
        return client

    def check(self, tenant):
        limit = tenant.rate_limit
        window = tenant.rate_limit_window_seconds
        if limit <= 0 or window <= 0:
            raise TenantRateLimitConfigurationError(
                f"Invalid rate limit configuration for tenant {tenant.pk}"
            )

        key_prefix = f"ratelimit:tenant:{tenant.pk}:"
        try:
            values = self._client().eval(
                self.LUA_INCREMENT,
                0,
                key_prefix,
                window,
            )
            count = int(values[0])
            reset = int(values[2])
            remaining = max(limit - count, 0)
            return RateLimitResult(
                allowed=count <= limit,
                limit=limit,
                remaining=remaining,
                reset=reset,
            )
        except RedisError as exc:
            logger.warning(
                "Redis rate limiter unavailable for tenant %s: %s",
                tenant.pk,
                exc,
            )
            policy = settings.RATE_LIMIT_FAILURE_POLICY
            if policy == "closed":
                return RateLimitResult(
                    allowed=False,
                    limit=limit,
                    remaining=0,
                    reset=int(time.time()) + window,
                    unavailable=True,
                    fail_closed=True,
                )
            return RateLimitResult(
                allowed=True,
                limit=limit,
                remaining=limit,
                reset=int(time.time()) + window,
                unavailable=True,
            )

    def get_status(self, tenant):
        limit = tenant.rate_limit
        window = tenant.rate_limit_window_seconds
        if limit <= 0 or window <= 0:
            raise TenantRateLimitConfigurationError(
                f"Invalid rate limit configuration for tenant {tenant.pk}"
            )

        bucket = math.floor(time.time() / window)
        key = f"ratelimit:tenant:{tenant.pk}:{bucket}"
        try:
            client = self._client()
            count = int(client.get(key) or 0)
            ttl = int(client.ttl(key))
            reset = int(time.time()) + ttl if ttl >= 0 else (bucket + 1) * window
            return {
                "limit": limit,
                "used": count,
                "remaining": max(limit - count, 0),
                "reset": reset,
                "status": "limited" if count >= limit else "available",
            }
        except RedisError as exc:
            logger.warning(
                "Unable to read Redis rate-limit status for tenant %s: %s",
                tenant.pk,
                exc,
            )
            return {
                "limit": limit,
                "used": 0,
                "remaining": limit,
                "reset": int(time.time()) + window,
                "status": "unavailable",
            }
