"""Redis session/revocation store with in-memory fallback for unit tests."""

import time
from typing import Optional
import redis

from app.core.config import get_settings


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
        self._client: Optional[redis.Redis] = None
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
                pass
        self._memory_revoked[jti] = time.time() + ttl

    def is_revoked(self, jti: str) -> bool:
        if self._client is not None:
            try:
                return bool(self._client.exists(f"revoked:jti:{jti}"))
            except redis.RedisError:
                pass
        exp = self._memory_revoked.get(jti)
        if exp is None:
            return False
        if exp < time.time():
            self._memory_revoked.pop(jti, None)
            return False
        return True

    def ping(self) -> bool:
        if self._client is None:
            return True
        try:
            return bool(self._client.ping())
        except redis.RedisError:
            return False


_store: Optional[SessionStore] = None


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
