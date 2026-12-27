"""Redis store for revoked sessions and attempt counters.

If Redis is down, revoked sessions fall back to memory so that signed-in users keep working, while the
counters raise StoreUnavailableError: without them, passwords and codes could be guessed freely.
"""

import logging
import math
import threading
import time

import redis

from app.core.config import get_settings

logger = logging.getLogger("calcmateriais.security")


class StoreUnavailableError(Exception):
    """Redis is configured but did not answer."""


class SessionStore:
    def __init__(
        self,
        redis_url: str | None = None,
        *,
        host: str = "redis",
        port: int = 6379,
        password: str = "",
        db: int = 0,
    ) -> None:
        self._memory_revoked: dict[str, float] = {}
        self._memory_counters: dict[str, tuple[int, float]] = {}
        self._lock = threading.Lock()
        self._client: redis.Redis | None = None
        if redis_url and redis_url.startswith("memory://"):
            return
        if redis_url:
            self._client = redis.Redis.from_url(
                redis_url,
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
            )
        else:
            self._client = redis.Redis(
                host=host,
                port=port,
                password=password or None,
                db=db,
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
            )

    def revoke_jti(self, jti: str, ttl_seconds: int) -> None:
        ttl = max(1, ttl_seconds)
        if self._client is not None:
            try:
                self._client.setex(f"revoked:jti:{jti}", ttl, "1")
                return
            except redis.RedisError:
                self._warn_unavailable()
        self._memory_revoked[jti] = time.time() + ttl

    def is_revoked(self, jti: str) -> bool:
        if self._client is not None:
            try:
                return bool(self._client.exists(f"revoked:jti:{jti}"))
            except redis.RedisError:
                self._warn_unavailable()
        exp = self._memory_revoked.get(jti)
        if exp is None:
            return False
        if exp < time.time():
            self._memory_revoked.pop(jti, None)
            return False
        return True

    @staticmethod
    def _warn_unavailable() -> None:
        logger.warning("Redis indisponível: usando a memória deste processo.")

    @staticmethod
    def _unavailable(exc: redis.RedisError) -> StoreUnavailableError:
        logger.error("Redis indisponível para os limites de tentativas (%s).", type(exc).__name__)
        return StoreUnavailableError()

    def increment(self, key: str, ttl_seconds: int) -> int:
        """Add one to a counter that expires ttl_seconds after its first hit."""
        if self._client is not None:
            try:
                with self._client.pipeline(transaction=True) as pipe:
                    pipe.set(key, 0, ex=ttl_seconds, nx=True)
                    pipe.incr(key)
                    return int(pipe.execute()[1])
            except redis.RedisError as exc:
                raise self._unavailable(exc) from exc
        now = time.time()
        with self._lock:
            self._memory_counters = {k: v for k, v in self._memory_counters.items() if v[1] > now}
            count, expires_at = self._memory_counters.get(key, (0, now + ttl_seconds))
            self._memory_counters[key] = (count + 1, expires_at)
            return count + 1

    def get_count(self, key: str) -> int:
        if self._client is not None:
            try:
                return int(self._client.get(key) or 0)
            except redis.RedisError as exc:
                raise self._unavailable(exc) from exc
        count, expires_at = self._memory_counters.get(key, (0, 0.0))
        return count if expires_at > time.time() else 0

    def seconds_left(self, key: str) -> int:
        """Until the counter expires; at least one, for a Retry-After."""
        if self._client is not None:
            try:
                return max(1, int(self._client.ttl(key)))
            except redis.RedisError as exc:
                raise self._unavailable(exc) from exc
        _, expires_at = self._memory_counters.get(key, (0, 0.0))
        return max(1, math.ceil(expires_at - time.time()))

    def mark(self, key: str, ttl_seconds: int) -> None:
        """Set a counter to one and renew its expiration."""
        if self._client is not None:
            try:
                self._client.setex(key, ttl_seconds, 1)
                return
            except redis.RedisError as exc:
                raise self._unavailable(exc) from exc
        with self._lock:
            self._memory_counters[key] = (1, time.time() + ttl_seconds)

    def delete(self, key: str) -> None:
        if self._client is not None:
            try:
                self._client.delete(key)
                return
            except redis.RedisError as exc:
                raise self._unavailable(exc) from exc
        with self._lock:
            self._memory_counters.pop(key, None)

    def ping(self) -> bool:
        if self._client is None:
            return True
        try:
            return bool(self._client.ping())
        except redis.RedisError:
            return False


_store: SessionStore | None = None


def get_session_store() -> SessionStore:
    global _store
    if _store is None:
        cfg = get_settings()
        _store = SessionStore(
            cfg.redis_url,
            host=cfg.redis_host,
            port=cfg.redis_port,
            password=cfg.redis_password,
            db=cfg.redis_db,
        )
    return _store


def reset_session_store(redis_url: str = "memory://") -> SessionStore:
    global _store
    _store = SessionStore(redis_url)
    return _store
