# Tickets: Redis cache lab

Vertical slices from [PLAN.md](PLAN.md), built in order. A ticket starts only when every ticket in "Blocked by" is done.

How to work a ticket:
1. Set its status to `in progress`.
2. Write the failing tests first, then the code, until the ticket's tests and all earlier tests pass (`make test`).
3. Commit with the ticket id in the message, e.g. `T1: read path with cache-aside miss and hit`.
4. Set its status to `done`, fill in the commit hash, and add one line to "Notes" for anything the next ticket must know.

| # | Ticket | Blocked by | Status | Commit |
|---|---|---|---|---|
| T0 | Scaffold | none | done |  48d684f |
| T1 | Read path | T0 | done |  3cf1e49 |
| T2 | Writes | T1 | done |  db9fc77 |
| T3 | TTL, settings, inspection | T1 | done |  a747a92 |
| T4 | Demos | T1 | done |  2568d63 |
| T5 | Integration tests | T2, T3, T4 | done |  e3f3f04 |
| T6 | Live view | T2, T3, T4 | done |  fffebf0 |

## What each ticket delivers

**T0 Scaffold.** Build `template/` and `bin/new-project.sh` exactly as `SETUP.md` steps 6–7 describe, then run `bin/new-project.sh 08 redis-cache-lab python "Redis cache lab"` from `~/Developer/system-design`. Add `server/pyproject.toml`, `server/Dockerfile`, and `postgres` + `redis` + `app` services in `compose.yaml` as PLAN.md describes. Done when `make up` starts all three healthy and a stub `GET /healthz` answers on `localhost:8008`.

**T1 Read path.** `ProductCache.read()`, `PgProductStore`, `RedisCacheStore`, both fakes, `schema.sql` with the five seed products, `GET /api/products`. Tests 1–2.

**T2 Writes.** `POST`, `PUT`, `DELETE /api/products`; cache-aside invalidation; write-through rewrite; SET-failure fallback to DEL; validation errors as 400 and missing ids as 404. Tests 3–5 and `test_api.py`.

**T3 TTL, settings, inspection.** `POST /api/settings/ttl`, `POST /api/settings/cache-mode`, `GET` and `DELETE /api/cache` (SCAN only), `GET /api/stats`. Tests 6 and 9; the KEYS guard in the Makefile.

**T4 Demos.** `POST /api/demo/stale-cache`, `/fix-stale-cache`, `/cache-stampede`. Tests 7–8.

**T5 Integration tests.** `test_integration.py` passes against real Redis 7 and Postgres 18 started by testcontainers.

**T6 Live view.** `/ws/live` and `viz/` built to the brief's screen spec, animations and click flow. Done when the click flow (brief steps 1–8) runs in the browser without a manual fix.

## Notes

- T0: `bin/new-project.sh` escapes `&` in the test/dev commands (sed bug). Postgres schema and seed are applied by `PgProductStore.connect` at startup (`schema.sql`, idempotent).
- T1: the meta hash (`cachelab:meta:products:all`) is written and touched inside `RedisCacheStore`, not exposed on the `CacheStore` interface.
- T3: added `ProductCache.inspect()` and `clear()` beyond the PLAN interface; `snapshot()` returns a dict. `connections` in `/api/stats` is a constant true (a failing store call would already be a 500).
- T4: the 150 ms delay is applied only while `stampede()` runs (`db_delay=0.15` set in `main.py`).
- T6 hooks: `app.state.pc` is the ProductCache; `pc.snapshot()`, `await pc.inspect()` and `await pc.store.count()` give the `/ws/live` payload; static `viz/` is mounted at `/` and `VIZ_DIR` is `/srv/viz` in compose.
- T6: `/ws/live` is pushed by a 1 s ticker task plus a broadcast after every non-GET `/api/*` call and `GET /api/products` (in the existing middleware). Added `websockets` via `uvicorn[standard]` (uvicorn refuses WS without it). The live payload re-reads products from Postgres each tick but restores `last_sql`, so the query log is not polluted. WS test uses `TestClient` without `with` to skip the DB lifespan. Click flow verified in headless Chromium (playwright-core, scratch script, not committed).
