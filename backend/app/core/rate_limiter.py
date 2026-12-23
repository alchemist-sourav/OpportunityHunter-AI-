import logging
import threading
import time
from collections import defaultdict

import redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)


# ─── Redis-backed rate limiter ───────────────────────────────────────────────

class RedisRateLimiter:
    """Distributed rate limiter using Redis as the backend.

    Uses Redis INCR/EXPIRE for atomic counter operations.
    Falls back to disabled state if Redis is unavailable.

    :param redis_client: Optional Redis client instance.
    :param default_limit: Maximum requests per window.
    :param default_window: Time window in seconds.
    """

    def __init__(
        self,
        redis_client: redis.Redis | None = None,
        default_limit: int = 100,
        default_window: int = 60,
    ):
        self._redis = redis_client
        self._default_limit = default_limit
        self._default_window = default_window
        self._disabled = redis_client is None
        if self._disabled:
            logger.info(
                "Redis rate limiter disabled - using local fallback "
                "(reason: Redis client not provided)"
            )

    def _redis_incr(self, key: str, window: int) -> tuple[int, int | None]:
        """Atomically increment key and set expiry. Returns (count, ttl)."""
        if self._redis is None:
            return 0, None
        try:
            count = self._redis.incr(key)
            # Set expiry only on first increment (key was newly created)
            if count == 1:
                self._redis.expire(key, window)
            ttl = self._redis.ttl(key)
            return count, ttl
        except RedisError as exc:
            logger.warning("Redis INCR failed: %s", exc)
            return 0, None

    def check_and_limit(
        self, key: str, limit: int, window: int
    ) -> tuple[bool, int, int | None]:
        """Check if under limit and increment counter atomically.

        Returns (allowed, new_count, ttl_seconds).
        """
        if self._redis is None:
            return True, 0, None  # Allow through in local fallback mode
        try:
            count, ttl = self._redis_incr(key, window)
            allowed = count <= limit
            return allowed, count, ttl
        except RedisError as exc:
            logger.warning("Redis check-and-limit failed: %s", exc)
            return True, 0, None

    def get_rate_limit_headers(self, count: int, limit: int, window: int) -> dict[str, str]:
        """Generate rate limit response headers.

        :param count: The current request count (after this request if allowed).
        :param limit: The maximum allowed count.
        :param window: The time window in seconds.
        """
        remaining = max(0, limit - count)
        reset = int(time.time() + window)
        return {
            "X-RateLimit-Limit": str(limit),
            "X-RateLimit-Remaining": str(remaining),
            "X-RateLimit-Reset": str(reset),
        }


# ─── Local in-memory fallback ────────────────────────────────────────────────

class LocalRateLimiter:
    """Local in-memory rate limiter for use when Redis is unavailable.

    This is a per-process fallback that does NOT synchronize across
    multiple application instances. For single-instance deployments only.

    Thread-safe via threading.Lock.
    """

    def __init__(self, default_limit: int = 100, default_window: int = 60):
        self._default_limit = default_limit
        self._default_window = default_window
        self._lock = threading.Lock()
        # key -> list of timestamps
        self._storage: dict[str, list[float]] = defaultdict(list)

    def check_and_limit(self, key: str, limit: int, window: int) -> tuple[bool, int, int | None]:
        """Check rate limit and increment counter. Returns (allowed, new_count, ttl_seconds).

        The returned new_count reflects the count AFTER this request
        if allowed, or the current count if denied.
        """
        limit_val = limit or self._default_limit
        window_val = window or self._default_window
        now = time.time()

        with self._lock:
            timestamps = self._storage[key]
            # Remove timestamps outside the window
            self._storage[key] = [t for t in timestamps if now - t < window_val]

            current_count_before = len(self._storage[key])
            allowed = current_count_before < limit_val

            if allowed:
                self._storage[key].append(now)
                current_count_after = len(self._storage[key])
            else:
                current_count_after = current_count_before

            # TTL: time until the oldest timestamp expires
            if current_count_after > 0:
                ttl = max(0, window_val - (now - self._storage[key][0]))
            else:
                ttl = window_val
            return allowed, current_count_after, int(ttl)

    def get_rate_limit_headers(self, count: int, limit: int, window: int) -> dict[str, str]:
        """Generate rate limit response headers.

        :param count: The current request count (after this request if allowed).
        :param limit: The maximum allowed count.
        :param window: The time window in seconds.
        """
        remaining = max(0, limit - count)
        reset = int(time.time() + window)
        return {
            "X-RateLimit-Limit": str(limit),
            "X-RateLimit-Remaining": str(remaining),
            "X-RateLimit-Reset": str(reset),
        }


# ─── Global rate limiter instance ─────────────────────────────────────────────

_redis_client: redis.Redis | None = None
_local_limiter = LocalRateLimiter()
_global_limiter: RedisRateLimiter | None = None


def init_rate_limiter(redis_url: str | None = None) -> None:
    """Initialize the global rate limiter.

    :param redis_url: Redis connection URL (e.g. "redis://localhost:6379").
        If None or Redis is unavailable, local fallback is used.
    """
    global _redis_client, _global_limiter

    if redis_url:
        try:
            _redis_client = redis.from_url(redis_url, decode_responses=True)
            # Test connection
            _redis_client.ping()
            _global_limiter = RedisRateLimiter(redis_client=_redis_client)
            logger.info("Redis rate limiter initialized")
        except (RedisError, OSError, ValueError) as exc:
            logger.warning("Could not connect to Redis, using local fallback: %s", exc)
            _redis_client = None
            _global_limiter = LocalRateLimiter()
    else:
        _redis_client = None
        _global_limiter = LocalRateLimiter()
        logger.info("Redis rate limiter not configured, using local fallback")


def get_rate_limiter() -> RedisRateLimiter | LocalRateLimiter:
    """Get the global rate limiter instance."""
    if _global_limiter is None:
        init_rate_limiter()
    return _global_limiter


# ─── Convenience function ─────────────────────────────────────────────────────

def check_rate_limit(
    identifier: str,
    limit: int | None = None,
    window: int | None = None,
) -> tuple[bool, int, int | None, dict[str, str]]:
    """Convenience function to check rate limit and get headers in one operation.

    This is the preferred API - it calls the limiter's check_and_limit
    once and then generates headers from the result, avoiding double-counting.

    :param identifier: Client identifier (IP or user ID).
    :param limit: Maximum requests. Defaults to config value.
    :param window: Time window in seconds. Defaults to config value.
    :returns: (allowed, current_count_after, ttl_seconds, headers)
    """
    limiter = get_rate_limiter()
    limit_val = limit or limiter._default_limit
    window_val = window or limiter._default_window
    allowed, count, ttl = limiter.check_and_limit(identifier, limit_val, window_val)
    headers = limiter.get_rate_limit_headers(count, limit_val, window_val)
    return allowed, count, ttl, headers


# ─── Pre-configured limit sets ────────────────────────────────────────────────

# Anonymous public API: 200 requests per minute per IP
ANON_LIMIT = 200
ANON_WINDOW = 60

# Authenticated API: 500 requests per minute per user
AUTH_LIMIT = 500
AUTH_WINDOW = 60

# Discovery endpoint: 20 requests per hour per user (in addition to DB quotas)
DISCOVERY_LIMIT = 20
DISCOVERY_WINDOW = 3600

# Auth endpoint: 10 requests per minute per IP (brute-force protection)
AUTH_ENDPOINT_LIMIT = 10
AUTH_ENDPOINT_WINDOW = 60