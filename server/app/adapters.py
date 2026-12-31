import time
from decimal import Decimal
from pathlib import Path

import asyncpg
from redis.asyncio import Redis

from app.core import CacheEntry, Product


class PgProductStore:
    def __init__(self, pool: asyncpg.Pool):
        self.pool = pool
        self.last_sql = ""

    @classmethod
    async def connect(cls, dsn: str) -> "PgProductStore":
        store = cls(await asyncpg.create_pool(dsn))
        await store.pool.execute((Path(__file__).parent / "schema.sql").read_text())
        return store

    async def _fetch(self, sql: str, *args):
        self.last_sql = sql
        return await self.pool.fetch(sql, *args)

    async def _fetchrow(self, sql: str, *args):
        self.last_sql = sql
        return await self.pool.fetchrow(sql, *args)

    async def find_all(self) -> list[Product]:
        rows = await self._fetch("SELECT id, name, price, description FROM products ORDER BY id")
        return [Product(**r) for r in rows]

    async def count(self) -> int:
        return await self.pool.fetchval("SELECT count(*) FROM products")

    async def insert(self, name: str, price: Decimal, description: str) -> Product:
        row = await self._fetchrow(
            "INSERT INTO products (name, price, description) VALUES ($1, $2, $3) "
            "RETURNING id, name, price, description", name, price, description)
        return Product(**row)

    async def update(self, id: int, name: str | None, price: Decimal | None) -> Product | None:
        row = await self._fetchrow(
            "UPDATE products SET name = COALESCE($2, name), price = COALESCE($3, price) WHERE id = $1 "
            "RETURNING id, name, price, description", id, name, price)
        return Product(**row) if row else None

    async def delete(self, id: int) -> bool:
        return await self._fetchrow("DELETE FROM products WHERE id = $1 RETURNING id", id) is not None


def _meta_key(key: str) -> str:
    return key.replace("cachelab:", "cachelab:meta:", 1)


class RedisCacheStore:
    """Value under `key`, plus a hash under the meta key with the same TTL."""

    def __init__(self, redis: Redis):
        self.r = redis  # must use decode_responses=True

    async def get(self, key: str) -> str | None:
        value = await self.r.get(key)
        if value is not None:
            await self.r.hset(_meta_key(key), "last_accessed_at", time.time())
        return value

    async def set(self, key: str, value: str, ttl: int) -> None:
        now = time.time()
        async with self.r.pipeline() as p:
            p.set(key, value, ex=ttl)
            p.hset(_meta_key(key), mapping={"created_at": now, "last_accessed_at": now})
            p.expire(_meta_key(key), ttl)
            await p.execute()

    async def delete(self, key: str) -> None:
        await self.r.delete(key, _meta_key(key))

    async def entries(self, prefix: str) -> list[CacheEntry]:
        out = []
        async for key in self.r.scan_iter(match=prefix + "*"):
            value = await self.r.get(key)
            if value is None:
                continue
            meta = await self.r.hgetall(_meta_key(key))
            out.append(CacheEntry(key, value, await self.r.ttl(key),
                                  float(meta.get("created_at", 0)), float(meta.get("last_accessed_at", 0))))
        return sorted(out, key=lambda e: e.key)

    async def memory(self) -> dict:
        info = await self.r.info("memory")
        return {"used": info["used_memory"], "peak": info["used_memory_peak"]}
