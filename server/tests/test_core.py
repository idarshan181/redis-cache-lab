from decimal import Decimal

from app.core import Delete, Mode, Product, ProductCache, Update
from tests.fakes import Clock, InMemoryCacheStore, InMemoryProductStore

KEY = "cachelab:products:all"
ROWS = [Product(1, "Chef knife", Decimal("2400.00"), "k"), Product(2, "Skillet", Decimal("1850.00"), "m")]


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
    assert [p["name"] for p in r.data] == ["Chef knife", "Skillet"]
    assert store.reads == 1
    (entry,) = await cache.entries("cachelab:products:")
    assert (entry.key, entry.ttl_seconds) == (KEY, 60)


async def test_second_read_is_a_hit_without_touching_postgres():
    pc, store, _, _ = make()
    await pc.read()
    r = await pc.read()
    assert (r.source, r.cache_status, r.stale) == ("redis", "hit", False)
    assert r.path == ["client", "api", "redis", "api", "client"]
    assert [p["name"] for p in r.data] == ["Chef knife", "Skillet"]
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


async def test_ttl_expiry_gives_a_miss_after_exactly_ttl_seconds():
    pc, _, _, clock = make(ttl=10)
    assert (await pc.read()).cache_status == "miss"
    clock.advance(9)
    assert (await pc.read()).cache_status == "hit"
    clock.advance(1)
    assert (await pc.read()).cache_status == "miss"


async def test_stale_flag_clears_once_ttl_expiry_reloads_fresh_data():
    pc, _, _, clock = make(ttl=10)
    await pc.simulate_stale(1, Decimal("9999"))
    assert (await pc.read()).stale is True
    clock.advance(10)
    assert (await pc.read()).cache_status == "miss"  # fresh load from Postgres
    r = await pc.read()
    assert (r.cache_status, r.stale) == ("hit", False)
    assert r.data[0]["price"] == 9999


async def test_activity_log_keeps_the_newest_80_lines():
    pc, _, _, _ = make()
    for _ in range(100):
        await pc.read()
    lines = pc.snapshot()["log"]
    assert len(lines) == 80
    assert lines[0].endswith("CACHE HIT")
    await pc.clear()
    assert pc.snapshot()["log"][0] == "CACHE CLEARED"
    assert len(pc.snapshot()["log"]) == 80


async def test_counters_and_last_sql_follow_reads_and_writes():
    pc, _, _, _ = make()
    await pc.read()
    await pc.read()
    await pc.write(Update(1, "K2", None))
    s = pc.snapshot()
    assert (s["cache"]["hits"], s["cache"]["misses"]) == (1, 1)
    assert (s["database"]["reads"], s["database"]["writes"]) == (1, 1)
    assert s["database"]["last_sql"]


async def test_clear_removes_cached_products_and_inspect_shows_them():
    pc, _, _, _ = make(ttl=30)
    await pc.read()
    view = await pc.inspect()
    assert view["key_count"] == 1
    assert (view["entries"][0]["key"], view["entries"][0]["ttl_seconds"]) == (KEY, 30)
    await pc.clear()
    assert (await pc.inspect())["key_count"] == 0


async def test_stale_demo_primes_a_cold_cache_then_serves_old_price_until_fixed():
    pc, store, cache, _ = make()
    assert await cache.entries("cachelab:products:") == []
    s = await pc.simulate_stale(1, Decimal("9999"))
    assert s.found and s.stale
    assert s.postgres_product["price"] == 9999.0
    assert s.redis_cached_product["price"] == 2400.0
    r = await pc.read()
    assert (r.cache_status, r.stale, r.data[0]["price"]) == ("hit", True, 2400.0)
    await pc.fix_stale()
    r = await pc.read()
    assert (r.cache_status, r.stale, r.data[0]["price"]) == ("miss", False, 9999.0)


async def test_stale_demo_on_a_missing_product_is_not_found():
    pc, _, _, _ = make()
    assert not (await pc.simulate_stale(99, Decimal("1"))).found


async def test_stampede_without_coalescing_queries_once_per_request():
    pc, store, _, _ = make(db_delay=0.15)
    r = await pc.stampede(20, coalesce=False)
    assert (r.total_requests, r.postgres_queries, r.served_from_shared_fetch) == (20, 20, 0)
    assert store.reads == 20


async def test_stampede_with_coalescing_queries_exactly_once():
    pc, store, cache, _ = make(db_delay=0.15)
    r = await pc.stampede(20, coalesce=True)
    assert (r.total_requests, r.cache_misses, r.postgres_queries, r.served_from_shared_fetch) == (20, 20, 1, 19)
    assert store.reads == 1
    assert len(await cache.entries("cachelab:products:")) == 1
    assert pc._inflight == {}
    assert (await pc.read()).cache_status == "hit"
