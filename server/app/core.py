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
HIT_PATH = ["client", "api", "redis", "api", "client"]
WRITE_PATH = ["client", "api", "postgres", "api", "redis", "api", "client"]
MISS_PATH = ["client", "api", "redis", "api", "postgres", "api", "redis", "api", "client"]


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
        self.log: list[str] = []  # newest first

    def configure(self, ttl: int | None = None, mode: Mode | None = None) -> None:
        if ttl is not None:
            self.ttl = ttl
        if mode is not None:
            self.mode = mode

    def _log(self, line: str) -> None:
        self.log.insert(0, line)
        del self.log[80:]

    async def read(self) -> ReadResult:
        started = time.perf_counter()
        raw = await self.cache.get(KEY)
        if raw is not None:
            self._log("GET /api/products → CACHE HIT" + (" (stale)" if self.stale else ""))
            data, source, status, path = json.loads(raw), "redis", "hit", HIT_PATH
        else:
            self._log("GET /api/products → CACHE MISS")
            data = await self._load()
            source, status, path = "postgres", "miss", MISS_PATH
        ms = (time.perf_counter() - started) * 1000
        return ReadResult(data, source, status, path, self.stale and status == "hit", KEY, ms)

    async def _load(self) -> list[dict]:
        rows = [p.to_dict() for p in await self.store.find_all()]
        self._log(f"PostgreSQL queried → {len(rows)} records")
        await self.cache.set(KEY, json.dumps(rows), self.ttl)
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
