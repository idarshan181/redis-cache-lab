import httpx

from app.main import app


async def test_healthz():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        r = await c.get("/healthz")
    assert r.status_code == 200


async def test_get_products_reports_miss_then_hit():
    from decimal import Decimal

    from app.core import Product, ProductCache
    from tests.fakes import Clock, InMemoryCacheStore, InMemoryProductStore

    clock = Clock()
    app.state.pc = ProductCache(InMemoryProductStore([Product(1, "Keyboard", Decimal("1200.00"))]),
                                InMemoryCacheStore(clock), now=clock)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        first = (await c.get("/api/products")).json()
        second = (await c.get("/api/products")).json()
    assert (first["source"], first["cache_status"]) == ("postgres", "miss")
    assert (second["source"], second["cache_status"]) == ("redis", "hit")
    assert second["data"][0]["name"] == "Keyboard"
