from decimal import Decimal

from app.core import CacheEntry, Product


class Clock:
    """A `now` the test moves forward by hand."""

    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float):
        self.t += seconds


class InMemoryProductStore:
    def __init__(self, rows: list[Product] | None = None):
        self.rows = list(rows or [])
        self.reads = 0
        self.last_sql = ""

    async def find_all(self) -> list[Product]:
        self.reads += 1
        self.last_sql = "SELECT id, name, price, description FROM products ORDER BY id"
        return sorted(self.rows, key=lambda p: p.id)

    async def insert(self, name: str, price: Decimal, description: str) -> Product:
        row = Product(max((r.id for r in self.rows), default=0) + 1, name, price, description)
        self.rows.append(row)
        return row

    async def update(self, id: int, name: str | None, price: Decimal | None) -> Product | None:
        row = next((r for r in self.rows if r.id == id), None)
        if row is not None:
            row.name = name if name is not None else row.name
            row.price = price if price is not None else row.price
        return row

    async def count(self) -> int:
        return len(self.rows)

    async def delete(self, id: int) -> bool:
        before = len(self.rows)
        self.rows = [r for r in self.rows if r.id != id]
        return len(self.rows) < before


class InMemoryCacheStore:
    def __init__(self, now):
        self.now = now
        self.values: dict[str, tuple[str, float]] = {}  # key -> (value, expires_at)
        self.meta: dict[str, dict[str, float]] = {}
        self.fail_set = False

    def _live(self, key: str) -> str | None:
        item = self.values.get(key)
        if item is None or item[1] <= self.now():
            self.values.pop(key, None)
            self.meta.pop(key, None)
            return None
        return item[0]

    async def get(self, key: str) -> str | None:
        value = self._live(key)
        if value is not None:
            self.meta[key]["last_accessed_at"] = self.now()
        return value

    async def set(self, key: str, value: str, ttl: int) -> None:
        if self.fail_set:
            raise ConnectionError("redis down")
        self.values[key] = (value, self.now() + ttl)
        self.meta[key] = {"created_at": self.now(), "last_accessed_at": self.now()}

    async def delete(self, key: str) -> None:
        self.values.pop(key, None)
        self.meta.pop(key, None)

    async def entries(self, prefix: str) -> list[CacheEntry]:
        out = []
        for key in sorted(self.values):
            value = self._live(key)
            if value is not None and key.startswith(prefix):
                m = self.meta[key]
                ttl = round(self.values[key][1] - self.now())
                out.append(CacheEntry(key, value, ttl, m["created_at"], m["last_accessed_at"]))
        return out

    async def memory(self) -> dict:
        used = sum(len(v) for v, _ in self.values.values())
        return {"used": used, "peak": used}
