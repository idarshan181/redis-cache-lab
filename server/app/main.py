import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from redis.asyncio import Redis

from app.adapters import PgProductStore, RedisCacheStore
from app.core import ProductCache


@asynccontextmanager
async def lifespan(app: FastAPI):
    store = await PgProductStore.connect(os.environ["DATABASE_URL"])
    redis = Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
    app.state.pc = ProductCache(store, RedisCacheStore(redis))
    yield
    await store.pool.close()
    await redis.aclose()


app = FastAPI(lifespan=lifespan)


@app.get("/healthz")
async def healthz():
    return {"ok": True}


@app.get("/api/products")
async def get_products(request: Request):
    r = await request.app.state.pc.read()
    return {"data": r.data, "source": r.source, "cache_status": r.cache_status,
            "response_time_ms": round(r.response_time_ms, 2), "cache_key": r.cache_key,
            "path": r.path, "stale": r.stale}


# Mounted last so it never shadows /api or /healthz.
viz = Path(os.environ.get("VIZ_DIR") or Path(__file__).resolve().parents[2] / "viz")
if viz.is_dir():
    app.mount("/", StaticFiles(directory=viz, html=True))
