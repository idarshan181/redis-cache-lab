import os
from contextlib import asynccontextmanager
from pathlib import Path

from decimal import Decimal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator
from fastapi.staticfiles import StaticFiles
from redis.asyncio import Redis

from app.adapters import PgProductStore, RedisCacheStore
from app.core import Create, Delete, ProductCache, Update


@asynccontextmanager
async def lifespan(app: FastAPI):
    store = await PgProductStore.connect(os.environ["DATABASE_URL"])
    redis = Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
    app.state.pc = ProductCache(store, RedisCacheStore(redis))
    yield
    await store.pool.close()
    await redis.aclose()


app = FastAPI(lifespan=lifespan)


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


# Mounted last so it never shadows /api or /healthz.
viz = Path(os.environ.get("VIZ_DIR") or Path(__file__).resolve().parents[2] / "viz")
if viz.is_dir():
    app.mount("/", StaticFiles(directory=viz, html=True))
