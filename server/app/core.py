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


class ProductStore(Protocol):
    last_sql: str

    async def find_all(self) -> list[Product]: ...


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
