"""Cache em memória com TTL — protege a quota da The Odds API (~500 req/mês).

Single-instance (Render free tier roda 1 worker); reinício limpa o cache, o que
é aceitável. Não persiste em disco.
"""
import threading
import time

_store: dict[str, tuple[float, object]] = {}
_lock = threading.Lock()


def get(key: str, ttl: float):
    """Retorna o valor cacheado se ainda dentro do TTL (segundos), senão None."""
    with _lock:
        item = _store.get(key)
        if item is None:
            return None
        ts, value = item
        if time.monotonic() - ts > ttl:
            _store.pop(key, None)
            return None
        return value


def put(key: str, value) -> None:
    with _lock:
        _store[key] = (time.monotonic(), value)
