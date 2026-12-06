from decimal import Decimal

from app.core import Product, ProductCache
from tests.fakes import Clock, InMemoryCacheStore, InMemoryProductStore

KEY = "cachelab:products:all"
ROWS = [Product(1, "Keyboard", Decimal("1200.00"), "k"), Product(2, "Mouse", Decimal("500.00"), "m")]


def make(**kw):
    clock = Clock()
    store = InMemoryProductStore(ROWS)
    cache = InMemoryCacheStore(clock)
    return ProductCache(store, cache, now=clock, **kw), store, cache, clock


async def test_first_read_is_a_miss_that_fills_the_cache():
    pc, store, cache, _ = make(ttl=60)
    r = await pc.read()
    assert (r.source, r.cache_status) == ("postgres", "miss")
    assert r.path == ["client", "api", "redis", "api", "postgres", "api", "redis", "api", "client"]
    assert [p["name"] for p in r.data] == ["Keyboard", "Mouse"]
    assert store.reads == 1
    (entry,) = await cache.entries("cachelab:products:")
    assert (entry.key, entry.ttl_seconds) == (KEY, 60)


async def test_second_read_is_a_hit_without_touching_postgres():
    pc, store, _, _ = make()
    await pc.read()
    r = await pc.read()
    assert (r.source, r.cache_status, r.stale) == ("redis", "hit", False)
    assert r.path == ["client", "api", "redis", "api", "client"]
    assert [p["name"] for p in r.data] == ["Keyboard", "Mouse"]
    assert store.reads == 1
