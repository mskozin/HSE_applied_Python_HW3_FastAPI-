import redis
from typing import Optional


class RedisClient:
    def __init__(self, redis_url: Optional[str] = None, disabled: bool = False):
        self.disabled = disabled
        self._data = {}  # In-memory storage for testing
        if not disabled and redis_url:
            try:
                self.redis = redis.from_url(redis_url, decode_responses=True)
            except redis.ConnectionError:
                self.disabled = True
                self.redis = None
        else:
            self.redis = None

    def get(self, key: str) -> Optional[str]:
        if self.disabled:
            return self._data.get(key)
        return self.redis.get(key) if self.redis else None

    def set(self, key: str, value: str, expire: Optional[int] = None) -> bool:
        if self.disabled:
            self._data[key] = value
            return True
        if self.redis:
            if expire:
                return bool(self.redis.setex(key, expire, value))
            return bool(self.redis.set(key, value))
        return False

    def delete(self, key: str) -> int:
        if self.disabled:
            return self._data.pop(key, 0)
        return self.redis.delete(key) if self.redis else 0

    def exists(self, key: str) -> bool:
        if self.disabled:
            return key in self._data
        return bool(self.redis.exists(key)) if self.redis else False

    def incr(self, key: str) -> int:
        if self.disabled:
            val = int(self._data.get(key, 0)) + 1
            self._data[key] = str(val)
            return val
        return self.redis.incr(key) if self.redis else 0

    def close(self):
        if self.redis:
            self.redis.close()


# Глобальный клиент Redis
redis_client = RedisClient(disabled=True)  # По умолчанию отключен для тестов


def get_redis() -> RedisClient:
    """Зависимость для получения клиента Redis."""
    return redis_client


def init_redis(redis_url: str):
    """Инициализация Redis клиента для продакшена."""
    global redis_client
    redis_client = RedisClient(redis_url=redis_url)
