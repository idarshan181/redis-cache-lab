# Plan: Redis cache lab

Brief: `docs/BRIEF.md` (copied from `documentation/briefs/08-redis-cache.md` by `new-project.sh`).

**Language change:** the brief says Java/Spring Boot. This repo uses **Python 3.12 + FastAPI** instead. Every behaviour, endpoint, screen and acceptance check in the brief still applies. Java names in the brief map to Python as in the table below.

The brief's behaviour came from a public demo repo with no licence. Build from the brief only; do not read, clone or copy that repo. The page and sample products were rewritten from scratch in December 2026; they were inspired by that repo.

## Core rule in my own words

(Darshan writes this after reading the brief: when a read goes to Redis, when it falls through to Postgres, and what a write must do to the cached copy.)

## Environment (overrides the brief)

| Thing | Brief says | This repo |
|---|---|---|
| Stack | Java 21, Spring Boot 3, Maven | Python 3.12, FastAPI, uvicorn, `uv` |
| Redis client | Lettuce `StringRedisTemplate` | `redis.asyncio` (redis-py) |
| Postgres client | `JdbcTemplate` | `asyncpg` |
| Coalescing map | `ConcurrentHashMap<String, CompletableFuture<…>>` | `dict[str, asyncio.Future]` (one process, one event loop) |
| Validation | Bean Validation | Pydantic models |
| Tests | JUnit + Testcontainers | pytest + pytest-asyncio + testcontainers-python |
| Shell and tasks | PowerShell, no `make` | WSL, `make up / test / dev / down` |
| API and viz | `localhost:8000` | `localhost:8008`; FastAPI serves `viz/` on the same port |
| Postgres | 16 on host port 5432 | 18 on host port 5508 (`postgres:18-alpine`) |
| Redis | host port 6379 | 7 on host port 6308 (`redis:7-alpine`) |
| DB user/db | `cachelab` | `app` / `app` from `.env` |

**One command runs everything.** `make up` (`docker compose up -d --build --wait`) starts `postgres`, `redis` and `app` together; there is no second terminal. The `app` service:
- builds from `server/Dockerfile` (written for this repo, `python:3.12-slim` + `uv`), with build context the repo root so `viz/` is included;
- runs `uvicorn app.main:app --host 0.0.0.0 --port 8008 --reload`, with `./server/app` and `./viz` bind-mounted so edits reload without a rebuild;
- reaches the databases by service name (`postgres:5432`, `redis:6379`) through `DATABASE_URL` and `REDIS_URL` set in compose, and waits for both health checks (`depends_on: condition: service_healthy`);
- publishes `127.0.0.1:8008:8008`.

`make logs` follows `docker compose logs -f app`. `make dev` (uvicorn on the host) stays available for debugging. Tests run on the host; integration tests start their own containers with testcontainers.

Uncomment the `redis` service in `compose.yaml` and give it a `redis-cli ping` health check. `server/pyproject.toml` declares test deps under `[project.optional-dependencies] test`, so CI's `pip install -e ".[test]"` and local `uv run --extra test pytest` both work.

## Design

One deep module, `ProductCache`, holds every rule in the brief. Routes and the WebSocket only translate HTTP to calls on it.

### Interface of `ProductCache`

```python
class ProductCache:
    def __init__(self, store: ProductStore, cache: CacheStore, now: Callable[[], float] = time.time,
                 ttl: int = 60, mode: Mode = Mode.CACHE_ASIDE, db_delay: float = 0.0): ...
    async def read(self) -> ReadResult                     # hit, miss, or stale hit
    async def write(self, change: ProductChange) -> WriteResult   # Create | Update | Delete dataclasses
    async def stampede(self, count: int, coalesce: bool) -> StampedeResult
    async def simulate_stale(self, product_id: int, new_price: Decimal) -> StaleResult
    async def fix_stale(self) -> None
    def configure(self, ttl: int | None = None, mode: Mode | None = None) -> None
    def snapshot(self) -> Snapshot                          # counters, last SQL, stale flag, last 80 log lines
```

What callers must know beyond the types:
- `read()` returns `source`, `cache_status`, `path` and `stale` exactly as the brief's rules say.
- `write()` always updates Postgres first, then touches the cache, then clears the stale flag.
- In write-through, a failed cache SET falls back to DEL and logs it; the call still succeeds.
- Update or delete of a missing id returns a not-found result; the route maps it to 404.
- Input validation (name 1–255, price > 0, non-empty PUT, TTL 1–86400, known mode, stampede count 1–50) happens in the routes via Pydantic, the trust boundary. `ProductCache` assumes valid input.

Hidden inside: hit/miss logic, JSON (de)serialising, TTL and the meta hash, the stale flag, counters, the activity log (newest first, keep 80), and request coalescing (`dict[str, asyncio.Future]`; the entry is removed when the load finishes, success or failure).

### Seams

| Seam | Real adapter | Fake adapter (tests) | What varies |
|---|---|---|---|
| `ProductStore` (Protocol): `find_all`, `insert`, `update`, `delete`, `count`, `last_sql` | `PgProductStore` (asyncpg pool) | `InMemoryProductStore` | where rows live |
| `CacheStore` (Protocol): `get`, `set(key, value, ttl)`, `delete`, `entries(prefix)` via `SCAN`, `memory` | `RedisCacheStore` (`redis.asyncio`) | `InMemoryCacheStore(now)` | where cached values live, and TTL |
| `now: Callable[[], float]` | `time.time` | a function returning a number the test moves forward | time, so TTL expiry is tested without waiting |

The 150 ms stampede delay (`db_delay`) lives in `ProductCache`'s loader, not in the store, so both store adapters stay plain.

### Layout

```
server/
  pyproject.toml
  app/
    __main__.py      uvicorn on 0.0.0.0:${API_PORT}
    main.py          FastAPI app, lifespan (pool + redis + ProductCache), routes, /ws/live, static viz
    core.py          ProductCache, Product, ProductChange, results, Mode, ProductStore, CacheStore protocols
    adapters.py      PgProductStore, RedisCacheStore
    schema.sql       products table + five seed rows
  tests/
    fakes.py         InMemoryProductStore, InMemoryCacheStore
    test_core.py     fast tests on fakes
    test_api.py      validation and 404s (httpx AsyncClient, fakes)
    test_integration.py   testcontainers Redis 7 + Postgres 18
viz/                 index.html, app.js, styles.css
```

## Test cases (numbers from the brief)

Fast tests on the fakes (`test_core.py`):
1. First `read()` is a miss: `source=postgres`, 9-step path, 1 db read, key set with the configured TTL.
2. Second `read()` is a hit: `source=redis`, 5-step path, still 1 db read.
3. Cache-aside write: Postgres updated, key deleted, `cache_status=invalidated`; next read is a miss with the new data.
4. Write-through write: key rewritten with the new value, `cache_status=written-through`; next read is a hit with the new value.
5. Write-through with a failing `CacheStore.set`: key deleted instead, log says so.
6. TTL 10 s: read (miss), move the clock 9 s, read (hit), move it 1 s more, read (miss).
7. Stale demo on a cold cache primes the key first, then Postgres shows 9999 while `read()` returns the old price with `stale=True`. `fix_stale()` deletes the key; next read is a miss.
8. Stampede, 20 requests, 150 ms delay: coalesced gives exactly 1 db query and 19 served from the shared fetch; uncoalesced gives more than 1 (expect 20).
9. Activity log keeps the newest 80 entries.

API tests (`test_api.py`): empty name, price ≤ 0 and empty PUT body give 400 with field errors; PUT/DELETE on a missing id give 404; TTL outside 1–86400 and unknown mode give 400. FastAPI returns 422 by default: add an exception handler so validation errors are 400, as the brief says.

Integration (`test_integration.py`), the brief's acceptance checks: miss then hit; cache-aside DELs; write-through rewrites; TTL expiry gives a miss (TTL 1 s, real wait); stale demo primes when cold; stampede 1 vs more than 1.

The Makefile `test` target also fails if `server/app` calls Redis `KEYS` (`! grep -rnE '\.keys\(' server/app`). Clearing uses `SCAN` only.

## Failure modes to inject

| Failure | My prediction | What actually happened |
|---|---|---|
| Write to Postgres without touching Redis (stale demo) | | |
| 20 concurrent GETs on a cold cache, no coalescing | | |
| Same, with coalescing | | |
| TTL 10 s, wait for expiry, GET | | |
| Write-through when the Redis SET fails | | |
| LRU capacity 3, insert a b c d, then access b and insert e (browser simulation) | | |

## Tickets

Tracked in [TICKETS.md](TICKETS.md).

## Who writes what this time

- Tests and core: implementer model, then Claude (Opus) explains every non-obvious line
- Core rule and predictions: Darshan, before reading the code

## Done when

`make test` is green, a single `make up` serves the page on `localhost:8008` with Postgres and Redis running, and the brief's click flow (steps 1–8) runs start to finish without a manual fix.
