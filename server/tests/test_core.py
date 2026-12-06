from decimal import Decimal

from app.core import Delete, Mode, Product, ProductCache, Update
from tests.fakes import Clock, InMemoryCacheStore, InMemoryProductStore

KEY = "cachelab:products:all"
ROWS = [Product(1, "Keyboard", Decimal("1200.00"), "k"), Product(2, "Mouse", Decimal("500.00"), "m")]


def make(**kw):
    clock = Clock()
    store = InMemoryProductStore([Product(r.id, r.name, r.price, r.description) for r in ROWS])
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


async def test_cache_aside_write_invalidates_and_next_read_misses_with_new_data():
    pc, store, cache, _ = make()
    await pc.read()
    w = await pc.write(Update(1, None, Decimal("999.00")))
    assert w.cache_status == "invalidated"
    assert store.rows[0].price == Decimal("999.00")
    assert await cache.entries("cachelab:products:") == []
    r = await pc.read()
    assert r.cache_status == "miss"
    assert r.data[0]["price"] == 999.0


async def test_write_through_rewrites_the_key_and_next_read_hits_with_new_data():
    pc, _, cache, _ = make(mode=Mode.WRITE_THROUGH)
    await pc.read()
    w = await pc.write(Update(1, None, Decimal("999.00")))
    assert w.cache_status == "written-through"
    (entry,) = await cache.entries("cachelab:products:")
    assert '"price": 999.0' in entry.value
    r = await pc.read()
    assert (r.cache_status, r.data[0]["price"]) == ("hit", 999.0)


async def test_write_through_falls_back_to_delete_when_cache_set_fails():
    pc, store, cache, _ = make(mode=Mode.WRITE_THROUGH)
    await pc.read()
    cache.fail_set = True
    w = await pc.write(Update(1, None, Decimal("999.00")))
    assert w.cache_status == "invalidated"
    assert store.rows[0].price == Decimal("999.00")
    assert await cache.entries("cachelab:products:") == []
    assert any("falling back to DEL" in line for line in pc.log)


async def test_update_and_delete_of_a_missing_id_report_not_found_and_leave_the_cache():
    pc, _, cache, _ = make()
    await pc.read()
    assert not (await pc.write(Update(99, "x", None))).found
    assert not (await pc.write(Delete(99))).found
    assert len(await cache.entries("cachelab:products:")) == 1
