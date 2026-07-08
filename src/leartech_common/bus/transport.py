"""Transport = the pluggable layer. Redis now; Maestro behind the SAME interface.
The Bus never touches Redis directly, so swapping transports changes no call sites."""
from __future__ import annotations
import threading
from typing import Callable, Protocol

Handler = Callable[[bytes], None]


class Transport(Protocol):
    def publish(self, topic: str, data: bytes) -> None: ...
    def subscribe(self, topic: str, handler: Handler) -> None: ...
    def close(self) -> None: ...


class InMemoryTransport:
    """Zero-dep synchronous transport for tests + the abstraction demo."""
    def __init__(self) -> None:
        self._subs: dict[str, list[Handler]] = {}
    def publish(self, topic: str, data: bytes) -> None:
        for h in list(self._subs.get(topic, [])):
            h(data)
    def subscribe(self, topic: str, handler: Handler) -> None:
        self._subs.setdefault(topic, []).append(handler)
    def close(self) -> None: ...


class RedisTransport:
    """Real Redis pub/sub (redis-py). Identical interface to InMemoryTransport."""
    def __init__(self, url: str = "redis://localhost:6379/0") -> None:
        import redis
        self._r = redis.Redis.from_url(url)
        self._closed = False
    def publish(self, topic: str, data: bytes) -> None:
        self._r.publish(topic, data)
    def subscribe(self, topic: str, handler: Handler) -> None:
        ps = self._r.pubsub(ignore_subscribe_messages=True)
        ps.subscribe(topic)
        def loop() -> None:
            for msg in ps.listen():
                if self._closed:
                    break
                if msg.get("type") == "message":
                    handler(msg["data"])
        threading.Thread(target=loop, daemon=True).start()
    def close(self) -> None:
        self._closed = True
        self._r.close()
