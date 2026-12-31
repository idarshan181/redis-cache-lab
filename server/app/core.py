import asyncio
import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Protocol

KEY = "cachelab:products:all"
PREFIX = "cachelab:"
PRODUCT_PREFIX = "cachelab:products:"


def _round_trips(*stores: str) -> list[str]:
    """The page animates this: client to API, out to each store and back, then the reply."""
    return ["client", "api", *(hop for store in stores for hop in (store, "api")), "client"]


HIT_PATH = _round_trips("redis")
WRITE_PATH = _round_trips("postgres", "redis")
MISS_PATH = _round_trips("redis", "postgres", "redis")


class Mode(str, Enum):
    CACHE_ASIDE = "cache-aside"
    WRITE_THROUGH = "write-through"


@dataclass
class Product:
    id: int
    name: str
    price: Decimal
    description: str = ""

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "price": float(self.price), "description": self.description}


@dataclass
class CacheEntry:
    key: str
    value: str
    ttl_seconds: int
    created_at: float
    last_accessed_at: float


@dataclass
class ReadResult:
    data: list[dict]
    source: str
    cache_status: str
    path: list[str]
    stale: bool
    cache_key: str
    response_time_ms: float


@dataclass
class StaleResult:
    found: bool
    postgres_product: dict | None = None
    redis_cached_product: dict | None = None
    stale: bool = False


@dataclass
class StampedeResult:
    coalesce: bool
    total_requests: int
    cache_misses: int
    postgres_queries: int
    served_from_shared_fetch: int
    elapsed_ms: float


@dataclass
class Create:
    name: str
    price: Decimal
    description: str = ""


@dataclass
class Update:
    id: int
    name: str | None = None
    price: Decimal | None = None


@dataclass
class Delete:
    id: int


ProductChange = Create | Update | Delete


@dataclass
class WriteResult:
    found: bool
    product: dict | None = None
    cache_status: str = ""
    path: list[str] | None = None


class ProductStore(Protocol):
    last_sql: str

    async def find_all(self) -> list[Product]: ...
    async def insert(self, name: str, price: Decimal, description: str) -> Product: ...
    async def update(self, id: int, name: str | None, price: Decimal | None) -> Product | None: ...
    async def delete(self, id: int) -> bool: ...
    async def count(self) -> int: ...


class CacheStore(Protocol):
    async def get(self, key: str) -> str | None: ...
    async def set(self, key: str, value: str, ttl: int) -> None: ...
    async def delete(self, key: str) -> None: ...
    async def entries(self, prefix: str) -> list[CacheEntry]: ...
    async def memory(self) -> dict: ...


class ProductCache:
    def __init__(self, store: ProductStore, cache: CacheStore, now: Callable[[], float] = time.time,
                 ttl: int = 60, mode: Mode = Mode.CACHE_ASIDE, db_delay: float = 0.0):
        self.store, self.cache, self.now = store, cache, now
        self.ttl, self.mode, self.db_delay = ttl, mode, db_delay
        self.stale = False
        self._delay = 0.0  # simulated DB latency, only while a stampede runs
        self._inflight: dict[str, asyncio.Future] = {}
        self.log: list[str] = []  # newest first
        self.hits = self.misses = self.db_reads = self.db_writes = 0
        self.requests = {"total": 0, "ok": 0, "failed": 0}

    def configure(self, ttl: int | None = None, mode: Mode | None = None) -> None:
        if ttl is not None:
            self.ttl = ttl
        if mode is not None:
            self.mode = mode

    def _log(self, line: str) -> None:
        self.log.insert(0, line)
        del self.log[80:]

    def count_request(self, ok: bool) -> None:
        self.requests["total"] += 1
        self.requests["ok" if ok else "failed"] += 1

    def snapshot(self) -> dict:
        return {
            "requests": dict(self.requests),
            "cache": {"hits": self.hits, "misses": self.misses, "ttl": self.ttl, "mode": self.mode.value},
            "database": {"reads": self.db_reads, "writes": self.db_writes, "last_sql": self.store.last_sql},
            "stale": self.stale,
            "log": list(self.log),
        }

    async def inspect(self) -> dict:
        entries = await self.cache.entries(PRODUCT_PREFIX)
        return {"entries": [e.__dict__ for e in entries], "key_count": len(entries),
                "memory": await self.cache.memory(), "hits": self.hits, "misses": self.misses}

    async def clear(self) -> None:
        for e in await self.cache.entries(PRODUCT_PREFIX):  # SCAN-based, never KEYS
            await self.cache.delete(e.key)
        self._log("CACHE CLEARED")

    async def read(self) -> ReadResult:
        return (await self._read(coalesce=False))[0]

    async def _read(self, coalesce: bool) -> tuple[ReadResult, bool]:
        """Returns the result and whether it was served from another request's in-flight load."""
        started = time.perf_counter()
        shared = False
        raw = await self.cache.get(KEY)
        if raw is not None:
            self.hits += 1
            self._log("GET /api/products → CACHE HIT" + (" (stale)" if self.stale else ""))
            data, source, status, path = json.loads(raw), "redis", "hit", HIT_PATH
        else:
            self.misses += 1
            self._log("GET /api/products → CACHE MISS")
            data, shared = await self._load_coalesced() if coalesce else (await self._load(), False)
            source, status, path = "postgres", "miss", MISS_PATH
        ms = (time.perf_counter() - started) * 1000
        return ReadResult(data, source, status, path, self.stale and status == "hit", KEY, ms), shared

    async def _load_coalesced(self) -> tuple[list[dict], bool]:
        if KEY in self._inflight:
            return await self._inflight[KEY], True
        fut = self._inflight[KEY] = asyncio.get_running_loop().create_future()
        try:
            data = await self._load()
            fut.set_result(data)
            return data, False
        except BaseException as e:
            fut.set_exception(e)
            fut.exception()  # mark retrieved so a load nobody waits on does not warn
            raise
        finally:
            del self._inflight[KEY]

    async def _load(self) -> list[dict]:
        self.db_reads += 1
        if self._delay:
            await asyncio.sleep(self._delay)
        rows = [p.to_dict() for p in await self.store.find_all()]
        self._log(f"PostgreSQL queried → {len(rows)} records")
        await self.cache.set(KEY, json.dumps(rows), self.ttl)
        self.stale = False  # the cache now matches Postgres again
        self._log(f"Redis SET → products:all (TTL {self.ttl}s)")
        return rows

    async def write(self, change: ProductChange) -> WriteResult:
        match change:
            case Create():
                found, product = True, await self.store.insert(change.name, change.price, change.description)
            case Update():
                product = await self.store.update(change.id, change.name, change.price)
                found = product is not None
            case Delete():
                product, found = None, await self.store.delete(change.id)
        if not found:
            return WriteResult(found=False)
        self.db_writes += 1
        status = await self._sync_cache()
        self.stale = False
        return WriteResult(True, product.to_dict() if product else None, status, WRITE_PATH)

    async def _sync_cache(self) -> str:
        if self.mode is Mode.WRITE_THROUGH:
            try:
                await self._load()  # re-reads Postgres and SETs
                self._log("Redis SET → products:all (write-through)")
                return "written-through"
            except Exception as e:
                self._log(f"Redis SET failed ({e}); falling back to DEL")
        await self.cache.delete(KEY)
        self._log("Redis DEL → products:all (invalidation)")
        return "invalidated"

    async def simulate_stale(self, product_id: int, new_price: Decimal) -> StaleResult:
        if not await self.cache.entries(PRODUCT_PREFIX):
            await self.read()  # prime, so there is something to go stale
        updated = await self.store.update(product_id, None, new_price)  # Postgres only
        if updated is None:
            return StaleResult(found=False)
        self.db_writes += 1
        self.stale = True
        self._log(f"PostgreSQL updated (product {product_id} → {new_price}) without touching Redis")
        cached = next((p for p in json.loads(await self.cache.get(KEY) or "[]") if p["id"] == product_id), None)
        return StaleResult(True, updated.to_dict(), cached, True)

    async def fix_stale(self) -> None:
        await self.cache.delete(KEY)
        self.stale = False
        self._log("Redis DEL → products:all (stale cache fixed)")

    async def stampede(self, count: int, coalesce: bool) -> StampedeResult:
        await self.cache.delete(KEY)
        self._log(f"Stampede: {count} concurrent reads, coalescing {'on' if coalesce else 'off'}")
        reads_before, started = self.db_reads, time.perf_counter()
        self._delay = self.db_delay
        try:
            results = await asyncio.gather(*(self._read(coalesce) for _ in range(count)))
        finally:
            self._delay = 0.0
        return StampedeResult(
            coalesce, count,
            sum(r.cache_status == "miss" for r, _ in results),
            self.db_reads - reads_before,
            sum(shared for _, shared in results),
            (time.perf_counter() - started) * 1000,
        )
