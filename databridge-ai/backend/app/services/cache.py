from collections import OrderedDict
from threading import RLock
from time import monotonic, time

from redis import Redis
from redis.exceptions import RedisError


class Cache:
    def __init__(self, url: str):
        self.redis = Redis.from_url(url, decode_responses=True, socket_timeout=0.3,
                                    socket_connect_timeout=0.3) if url else None
        self.entries: OrderedDict[str, tuple[float, str]] = OrderedDict()
        self.lock = RLock()
        self.retry_at = 0.0

    def _remote(self, operation: str, *args, **kwargs):
        if self.redis is not None and monotonic() >= self.retry_at:
            try:
                return getattr(self.redis, operation)(*args, **kwargs)
            except RedisError:
                self.retry_at = monotonic() + 30
        return None

    def get(self, key: str) -> str | None:
        remote = self._remote("get", key)
        if remote is not None:
            return remote
        with self.lock:
            entry = self.entries.get(key)
            if entry and entry[0] > monotonic():
                self.entries.move_to_end(key)
                return entry[1]
            self.entries.pop(key, None)
        return None

    def set(self, key: str, value: str, ttl: int) -> None:
        self._remote("set", key, value, ex=ttl)
        with self.lock:
            self.entries[key] = (monotonic() + ttl, value)
            self.entries.move_to_end(key)
            if len(self.entries) > 256:
                self.entries.popitem(last=False)

    def delete(self, key: str) -> None:
        self._remote("delete", key)
        with self.lock:
            self.entries.pop(key, None)

    def allowed(self, subject: str, limit: int) -> bool:
        key = f"databridge:rate:{int(time() // 60)}:{subject}"
        remote = self._remote("eval", "local n = redis.call('INCR', KEYS[1]); "
                              "if n == 1 then redis.call('EXPIRE', KEYS[1], 120) end; return n", 1, key)
        if remote is not None:
            return remote <= limit
        with self.lock:
            count = int(self.get(key) or 0) + 1
            self.set(key, str(count), 120)
        return count <= limit
