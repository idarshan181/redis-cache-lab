"""Acceptance checks from the brief against real Redis 7 and Postgres 18 (testcontainers)."""
import asyncio
from decimal import Decimal

import asyncpg
import pytest
from redis.asyncio import Redis
from testcontainers.community.postgres import PostgresContainer
from testcontainers.community.redis import RedisContainer

from app.adapters import PgProductStore, RedisCacheStore
from app.core import Mode, ProductCache, Update


@pytest.fixture(scope="session")
def pg_dsn():
    with PostgresContainer("postgres:18-alpine", driver=None) as pg:
        yield pg.get_connection_url()


@pytest.fixture(scope="session")
def redis_url():
    with RedisContainer("redis:7-alpine") as r:
        yield f"redis://{r.get_container_host_ip()}:{r.get_exposed_port(6379)}"


@pytest.fixture
async def env(pg_dsn, redis_url):
    conn = await asyncpg.connect(pg_dsn)
    await conn.execute("DROP TABLE IF EXISTS products")
    await conn.close()
    store = await PgProductStore.connect(pg_dsn)
    redis = Redis.from_url(redis_url, decode_responses=True)
    await redis.flushall()
    yield ProductCache(store, RedisCacheStore(redis), db_delay=0.15), redis
    await store.pool.close()
    await redis.aclose()


async def keys(redis):
    return sorted([k async for k in redis.scan_iter(match="cachelab:*")])


async def test_miss_then_hit_with_ttl_and_meta_hash(env):
    pc, redis = env
    first, second = await pc.read(), await pc.read()
    assert (first.source, first.cache_status, len(first.data)) == ("postgres", "miss", 5)
    assert (second.source, second.cache_status) == ("redis", "hit")
    assert await keys(redis) == ["cachelab:meta:products:all", "cachelab:products:all"]
    assert 0 < await redis.ttl("cachelab:products:all") <= 60
    assert 0 < await redis.ttl("cachelab:meta:products:all") <= 60
    assert pc.snapshot()["database"]["last_sql"].startswith("SELECT id, name")


async def test_cache_aside_write_deletes_the_key(env):
    pc, redis = env
    await pc.read()
    w = await pc.write(Update(1, None, Decimal("1.00")))
    assert w.cache_status == "invalidated"
    assert await keys(redis) == []
    r = await pc.read()
    assert (r.cache_status, r.data[0]["price"]) == ("miss", 1.0)


async def test_write_through_rewrites_the_key(env):
    pc, redis = env
    pc.configure(mode=Mode.WRITE_THROUGH)
    await pc.read()
    w = await pc.write(Update(1, None, Decimal("1.00")))
    assert w.cache_status == "written-through"
    assert '"price": 1.0' in await redis.get("cachelab:products:all")
    assert (await pc.read()).cache_status == "hit"


async def test_ttl_expiry_gives_a_miss(env):
    pc, _ = env
    pc.configure(ttl=1)
    assert (await pc.read()).cache_status == "miss"
    await asyncio.sleep(1.2)
    assert (await pc.read()).cache_status == "miss"


async def test_stale_demo_primes_when_cold_and_fix_clears_it(env):
    pc, redis = env
    s = await pc.simulate_stale(1, Decimal("9999"))
    assert (s.postgres_product["price"], s.redis_cached_product["price"]) == (9999.0, 1200.0)
    assert (await pc.read()).stale is True
    await pc.fix_stale()
    assert await keys(redis) == []
    assert (await pc.read()).data[0]["price"] == 9999.0


async def test_stampede_one_query_coalesced_more_without(env):
    pc, _ = env
    without = await pc.stampede(20, coalesce=False)
    with_ = await pc.stampede(20, coalesce=True)
    assert without.postgres_queries > 1
    assert (with_.postgres_queries, with_.served_from_shared_fetch) == (1, 19)


async def test_clear_removes_every_cachelab_key_using_scan(env):
    pc, redis = env
    await pc.read()
    await pc.clear()
    assert await keys(redis) == []
