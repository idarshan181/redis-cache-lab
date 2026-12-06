import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path

from decimal import Decimal

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator
from fastapi.staticfiles import StaticFiles
from redis.asyncio import Redis

from app.adapters import PgProductStore, RedisCacheStore
from app.core import Create, Delete, Mode, ProductCache, Update


@asynccontextmanager
async def lifespan(app: FastAPI):
    store = await PgProductStore.connect(os.environ["DATABASE_URL"])
    redis = Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
    app.state.pc = ProductCache(store, RedisCacheStore(redis), db_delay=0.15)
    ticker = asyncio.create_task(tick())
    yield
    ticker.cancel()
    await store.pool.close()
    await redis.aclose()


app = FastAPI(lifespan=lifespan)
sockets: set[WebSocket] = set()


async def build_stats(pc) -> dict:
    s = pc.snapshot()
    view = await pc.inspect()
    s["cache"]["keys"] = view["key_count"]
    s["database"]["records"] = await pc.store.count()
    s["connections"] = {"redis": True, "postgres": True}  # a failed call above would already be a 500
    s["log"] = s["log"][:30]
    return s


async def live_payload(pc) -> dict:
    last_sql = pc.store.last_sql
    rows = [p.to_dict() for p in await pc.store.find_all()]
    pc.store.last_sql = last_sql  # this peek must not show up as the app's last query
    return {"stats": await build_stats(pc), "cache": await pc.inspect(), "products": rows}


async def broadcast() -> None:
    if not sockets:
        return
    msg = await live_payload(app.state.pc)
    for ws in list(sockets):
        try:
            await ws.send_json(msg)
        except Exception:
            sockets.discard(ws)


async def tick() -> None:
    while True:
        await asyncio.sleep(1)
        try:
            await broadcast()
        except Exception:
            pass  # a bad second must not stop the ticker


class NewProduct(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    description: str = ""


class ProductPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    price: Decimal | None = Field(None, gt=0, max_digits=12, decimal_places=2)

    @model_validator(mode="after")
    def at_least_one(self):
        if self.name is None and self.price is None:
            raise ValueError("send name or price")
        return self


# FastAPI answers 422 by default; the brief wants 400.
@app.exception_handler(RequestValidationError)
async def bad_request(request: Request, exc: RequestValidationError):
    errors = [{"field": ".".join(str(x) for x in e["loc"][1:]) or "body", "message": e["msg"]} for e in exc.errors()]
    return JSONResponse({"errors": errors}, status_code=400)


class TtlBody(BaseModel):
    ttl: int = Field(ge=1, le=86400)


class ModeBody(BaseModel):
    mode: Mode


class StaleBody(BaseModel):
    product_id: int = 1
    new_price: Decimal = Field(Decimal(9999), gt=0, max_digits=12, decimal_places=2)


class StampedeBody(BaseModel):
    coalesce: bool = False
    count: int = Field(20, ge=1, le=50)


@app.middleware("http")
async def count_api_requests(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        request.app.state.pc.count_request(response.status_code < 400)
        if request.method != "GET" or request.url.path == "/api/products":
            await broadcast()
    return response


@app.get("/healthz")
async def healthz():
    return {"ok": True}


@app.get("/api/products")
async def get_products(request: Request):
    r = await request.app.state.pc.read()
    return {"data": r.data, "source": r.source, "cache_status": r.cache_status,
            "response_time_ms": round(r.response_time_ms, 2), "cache_key": r.cache_key,
            "path": r.path, "stale": r.stale}


async def write(request: Request, change, ok_status: int = 200):
    w = await request.app.state.pc.write(change)
    if not w.found:
        raise HTTPException(404, "product not found")
    return JSONResponse({"product": w.product, "cache_status": w.cache_status, "path": w.path}, status_code=ok_status)


@app.post("/api/products", status_code=201)
async def create_product(body: NewProduct, request: Request):
    return await write(request, Create(body.name, body.price, body.description), 201)


@app.put("/api/products/{id}")
async def update_product(id: int, body: ProductPatch, request: Request):
    return await write(request, Update(id, body.name, body.price))


@app.delete("/api/products/{id}")
async def delete_product(id: int, request: Request):
    return await write(request, Delete(id))


@app.post("/api/settings/ttl")
async def set_ttl(body: TtlBody, request: Request):
    request.app.state.pc.configure(ttl=body.ttl)
    return {"ttl": body.ttl}


@app.post("/api/settings/cache-mode")
async def set_mode(body: ModeBody, request: Request):
    request.app.state.pc.configure(mode=body.mode)
    return {"mode": body.mode.value}


@app.get("/api/cache")
async def get_cache(request: Request):
    return await request.app.state.pc.inspect()


@app.delete("/api/cache")
async def clear_cache(request: Request):
    await request.app.state.pc.clear()
    return {"cleared": True}


@app.get("/api/stats")
async def get_stats(request: Request):
    return await build_stats(request.app.state.pc)


@app.post("/api/demo/stale-cache")
async def stale_cache(request: Request, body: StaleBody = StaleBody()):
    r = await request.app.state.pc.simulate_stale(body.product_id, body.new_price)
    if not r.found:
        raise HTTPException(404, "product not found")
    return {"postgres_product": r.postgres_product, "redis_cached_product": r.redis_cached_product, "stale": r.stale}


@app.post("/api/demo/fix-stale-cache")
async def fix_stale_cache(request: Request):
    await request.app.state.pc.fix_stale()
    return {"stale": False}


@app.post("/api/demo/cache-stampede")
async def cache_stampede(request: Request, body: StampedeBody = StampedeBody()):
    r = await request.app.state.pc.stampede(body.count, body.coalesce)
    return {**r.__dict__, "elapsed_ms": round(r.elapsed_ms, 1)}


@app.websocket("/ws/live")
async def live(ws: WebSocket):
    await ws.accept()
    sockets.add(ws)
    try:
        await ws.send_json(await live_payload(ws.app.state.pc))
        while True:
            await ws.receive_text()  # we only push; this notices the disconnect
    except WebSocketDisconnect:
        pass
    finally:
        sockets.discard(ws)


# Mounted last so it never shadows /api or /healthz.
viz = Path(os.environ.get("VIZ_DIR") or Path(__file__).resolve().parents[2] / "viz")
if viz.is_dir():
    app.mount("/", StaticFiles(directory=viz, html=True))
