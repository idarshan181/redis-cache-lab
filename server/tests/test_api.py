from decimal import Decimal

import httpx
import pytest

from app.core import Product, ProductCache
from app.main import app
from tests.fakes import Clock, InMemoryCacheStore, InMemoryProductStore


@pytest.fixture
async def client():
    clock = Clock()
    app.state.pc = ProductCache(InMemoryProductStore([Product(1, "Chef knife", Decimal("2400.00"))]),
                                InMemoryCacheStore(clock), now=clock, db_delay=0.01)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        yield c


async def test_healthz(client):
    assert (await client.get("/healthz")).status_code == 200


async def test_get_products_reports_miss_then_hit(client):
    first = (await client.get("/api/products")).json()
    second = (await client.get("/api/products")).json()
    assert (first["source"], first["cache_status"]) == ("postgres", "miss")
    assert (second["source"], second["cache_status"]) == ("redis", "hit")
    assert second["data"][0]["name"] == "Chef knife"


async def test_write_then_read_through_the_api(client):
    r = await client.post("/api/products", json={"name": "Ladle", "price": 99.5})
    assert r.status_code == 201
    assert r.json()["cache_status"] == "invalidated"
    r = await client.put("/api/products/1", json={"price": 5})
    assert r.status_code == 200
    names = [p["name"] for p in (await client.get("/api/products")).json()["data"]]
    assert names == ["Chef knife", "Ladle"]
    assert (await client.delete("/api/products/2")).status_code == 200


@pytest.mark.parametrize("body", [{"name": "", "price": 1}, {"name": "x", "price": 0}, {"name": "x", "price": -3},
                                  {"name": "x" * 256, "price": 1}, {"price": 1}])
async def test_post_with_invalid_body_is_400_with_field_errors(client, body):
    r = await client.post("/api/products", json=body)
    assert r.status_code == 400
    assert r.json()["errors"][0]["field"]


async def test_put_with_empty_body_is_400(client):
    assert (await client.put("/api/products/1", json={})).status_code == 400


async def test_put_and_delete_of_a_missing_id_are_404(client):
    assert (await client.put("/api/products/99", json={"name": "x"})).status_code == 404
    assert (await client.delete("/api/products/99")).status_code == 404


@pytest.mark.parametrize("path,body", [("ttl", {"ttl": 0}), ("ttl", {"ttl": 86401}), ("ttl", {}),
                                       ("cache-mode", {"mode": "nope"}), ("cache-mode", {})])
async def test_invalid_settings_are_400(client, path, body):
    assert (await client.post(f"/api/settings/{path}", json=body)).status_code == 400


async def test_settings_inspect_clear_and_stats(client):
    assert (await client.post("/api/settings/ttl", json={"ttl": 10})).status_code == 200
    assert (await client.post("/api/settings/cache-mode", json={"mode": "write-through"})).status_code == 200
    await client.get("/api/products")
    cache = (await client.get("/api/cache")).json()
    assert (cache["key_count"], cache["entries"][0]["ttl_seconds"], cache["misses"]) == (1, 10, 1)
    stats = (await client.get("/api/stats")).json()
    assert (stats["cache"]["ttl"], stats["cache"]["mode"], stats["database"]["records"]) == (10, "write-through", 1)
    assert stats["requests"]["total"] >= 3
    assert (await client.delete("/api/cache")).status_code == 200
    assert (await client.get("/api/cache")).json()["key_count"] == 0
    assert (await client.get("/api/stats")).json()["log"][0] == "CACHE CLEARED"


async def test_demo_endpoints(client):
    r = (await client.post("/api/demo/stale-cache", json={})).json()
    assert (r["postgres_product"]["price"], r["redis_cached_product"]["price"], r["stale"]) == (9999.0, 2400.0, True)
    assert (await client.get("/api/products")).json()["stale"] is True
    assert (await client.post("/api/demo/fix-stale-cache")).status_code == 200
    assert (await client.get("/api/products")).json()["cache_status"] == "miss"
    s = (await client.post("/api/demo/cache-stampede", json={"coalesce": True, "count": 5})).json()
    assert (s["total_requests"], s["postgres_queries"], s["served_from_shared_fetch"]) == (5, 1, 4)
    assert (await client.post("/api/demo/cache-stampede", json={"count": 0})).status_code == 400
    assert (await client.post("/api/demo/cache-stampede", json={"count": 51})).status_code == 400
    assert (await client.post("/api/demo/stale-cache", json={"product_id": 99})).status_code == 404


def test_ws_live_sends_stats_cache_products_on_connect():
    from starlette.testclient import TestClient
    clock = Clock()
    app.state.pc = ProductCache(InMemoryProductStore([Product(1, "Chef knife", Decimal("2400.00"))]),
                                InMemoryCacheStore(clock), now=clock)
    with TestClient(app).websocket_connect("/ws/live") as ws:  # no `with` on the client: skips the DB lifespan
        msg = ws.receive_json()
    assert set(msg) == {"stats", "cache", "products"}
    assert msg["products"][0]["name"] == "Chef knife"
