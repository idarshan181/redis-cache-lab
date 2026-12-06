# Redis Cache Lab: how it works

**Start here:** run `make up`, open http://localhost:8008, keep this doc beside it. Every section below matches a button you can click.

Words in *italics* the first time are in the [Glossary](#glossary) at the bottom.

---

## 1. The whole thing in 30 seconds

Database is slow-ish. Redis is fast. So we keep a copy of the data in Redis.

That copy is the *cache*. The hard part is not storing the copy. The hard part is keeping the copy **true** when the real data changes.

This lab lets you watch every request travel, see when the copy is used or skipped, and break it on purpose.

Kitchen picture, used across the whole UI:

- **PostgreSQL = the walk-in fridge.** Holds everything. Real source of truth. Walking there takes time.
- **Redis = the pass.** The shelf by the kitchen door. Plates waiting there go out fast. But a plate on the pass can be old.

---

## 2. What we built

### The pieces

| Piece | Where | Job |
|---|---|---|
| Visualiser | `viz/` (plain HTML, CSS, JS) | Draws the request path, hit/miss, TTL, logs |
| API | `server/app/main.py` (FastAPI) | HTTP routes + live WebSocket feed |
| Core | `server/app/core.py` → `ProductCache` | All cache rules live here, nowhere else |
| Adapters | `server/app/adapters.py` | Talk to real Postgres and real Redis |
| Stack | `compose.yaml` + `Makefile` | One command starts app, Postgres, Redis |

### Ports (all bound to 127.0.0.1 only)

- App + visualiser: `8008`
- PostgreSQL 18: `5508` (never 5432, on purpose)
- Redis 7: `6308`

### Why the core looks the way it does

`ProductCache` is a *deep module*. Small outside, lots inside. Callers only use:

1. `read()`
2. `write(change)`
3. `simulate_stale(...)` and `fix_stale()`
4. `stampede(count, coalesce)`
5. `configure(ttl, mode)`

It never talks to Postgres or Redis directly. It talks to two *seams*:

- `ProductStore`: "give me products, save a product". Real one: `PgProductStore` (asyncpg). Fake one: `InMemoryProductStore`.
- `CacheStore`: "get, set with TTL, delete, list keys". Real one: `RedisCacheStore` (redis.asyncio). Fake one: `InMemoryCacheStore`.

The clock is also passed in (`now`). So tests can jump time forward instead of sleeping 60 seconds.

**Payoff:** fast tests run on fakes in milliseconds. Integration tests run on real Postgres + Redis via *testcontainers*. 40 tests, all green.

### How we built it, step by step

1. Read the brief (`docs/BRIEF.md`). Wrote `PLAN.md` and tickets T0–T6.
2. Wrote tests first.
3. Built the core (`ProductCache`) until tests passed.
4. Built the visualiser on top.
5. Broke it on purpose: stale cache, stampede.
6. Redesigned the UI (kitchen pass + transit line). Added `make shots` to check screenshots are fresh.
7. Made a 21-second brag video.

---

## 3. The read path: cache-aside

Every **GET DATA** click calls `GET /api/products`. The core runs `read()`.

```
1. Ask Redis for key cachelab:products:all
2. Found it?  → HIT.  Return it. Done.
3. Not found? → MISS. Ask Postgres for all products.
4.              Save result in Redis with SET ... EX <ttl>.
5.              Return it.
```

The orange tag on the transit line rides this route:

- **HIT:** client → api → redis → api → client
- **MISS:** client → api → redis → api → postgres → api → redis → api → client

One real local run: miss took **7.22 ms**, hit after it **0.49 ms**. About 15× faster. Over a real network the gap is usually bigger.

**Extra detail:** next to the data key, a small hash `cachelab:meta:products:all` stores `created_at` and `last_accessed_at`. Same TTL, so both die together. That is what the Redis panel shows.

**Try it:** click GET DATA twice. First is blue MISS. Second is green HIT.

---

## 4. Write options (Cache-aside / Write-through buttons)

When you create, update or delete a product, Postgres changes. Now the copy in Redis is wrong. You must do something. The lab has two choices.

### Option A: Cache-aside + invalidation (default)

**What it does:** write to Postgres, then `DEL` the Redis key. Status: `invalidated`.

Next GET misses and reloads fresh data.

- 👍 Dead simple. Hard to get wrong.
- 👍 Never stores data nobody asked for.
- 👎 The read after every write is a miss (slow trip to Postgres).
- 👎 Hot key that changes often keeps missing.

**Pick it when:** reads are much more common than writes. This is the default in most real systems.

### Option B: Write-through

**What it does:** write to Postgres, re-read the rows, `SET` them into Redis right away. Status: `written-through`.

If that SET fails, code falls back to `DEL` and logs it. Safe either way.

- 👍 Read right after a write is a HIT. Cache stays warm.
- 👎 Every write is slower (extra DB read + Redis SET).
- 👎 May fill cache with data nobody reads.
- 👎 Small race window between Postgres write and Redis SET.

**Pick it when:** people read the thing right after saving it. Profiles, carts, settings.

### Not built here: Write-behind

Write to cache first, sync to DB later. Fastest writes. But if cache crashes before syncing, data is lost. Use only when losing a few writes is OK (view counters, analytics).

### Quick compare

| | Cache-aside + DEL | Write-through |
|---|---|---|
| Write speed | fast | slower |
| Read after write | miss | hit |
| Complexity | low | medium |
| Risk | first read slow | wasted cache space, race window |

**Try it:** click Cache-aside, UPDATE RECORD on product 1, then GET DATA. Miss. Click Write-through, update again, GET DATA. Hit.

---

## 5. TTL (10 s / 30 s / 60 s / custom)

**What it does:** `SET ... EX ttl` tells Redis "delete this key after N seconds". Redis does it by itself. The bar on the key card counts down. When it hits zero, next GET misses.

Default is 60 s. Custom accepts 1 to 86400 (one day). `POST /api/settings/ttl`.

- **Short TTL:** fresher data. More misses. More load on Postgres.
- **Long TTL:** more hits. Old data lives longer.

**How to pick:** ask "how long can this data be wrong before someone gets hurt?"

- Prices, stock: seconds.
- Product descriptions: minutes to hours.
- Static config: hours.

**TTL is your safety net.** If some code forgets to invalidate, the bad copy still dies when TTL ends. Always set one.

**Try it:** pick 10 s. GET DATA. Watch the bar drain. GET again after it empties. Miss.

---

## 6. Stale cache (break it on purpose)

**What it does:** `POST /api/demo/stale-cache` changes product 1's price in Postgres **only**. Redis is not touched.

Now GET gives a HIT with the **old** price. The verdict turns red: stale. Postgres says one thing, the cache says another.

**FIX** (`POST /api/demo/fix-stale-cache`) runs `DEL` on the key. Next GET misses and loads the truth.

**Lesson:** stale data comes from any write that skips the cache rules. Real examples:

- Someone runs a manual SQL fix.
- A nightly batch job updates rows.
- Another service writes to the same database.

**Real-world fixes:**

1. All writes go through one module that always invalidates (like `ProductCache.write`).
2. Always keep a TTL as backup.
3. For writes your app can't see: *CDC* or pub/sub messages that tell the cache to drop the key.

**Try it:** open the Stale cache tab. Click Simulate stale cache, then GET DATA (red HIT, old price). Click FIX, then GET DATA (MISS, new price).

---

## 7. Cache stampede + coalescing

**The problem:** a popular key expires. 20 requests arrive at the same moment. All 20 miss. All 20 hit Postgres with the same query. Database melts. This is a *stampede* (also called thundering herd).

**What the demo does:** `POST /api/demo/cache-stampede` deletes the key, slows each DB call by 150 ms, then fires 20 reads at once (`asyncio.gather`).

- **Without coalescing:** 20 misses → **20 Postgres queries**.
- **With coalescing:** **1 Postgres query.** 19 requests wait and share its result.

**How coalescing works** (`_load_coalesced` in `core.py`):

1. First miss puts an empty *future* into `_inflight["cachelab:products:all"]`, then goes to Postgres.
2. Next misses see a future already there. They `await` it instead of querying.
3. First one finishes, fills the future. Everyone waiting wakes up with the same data.
4. Future is removed. Next miss starts fresh.

This pattern is called *single-flight*. The brief's Java version used `ConcurrentHashMap<String, CompletableFuture>`. Same idea.

- 👍 Protects DB when a hot key expires.
- 👎 Works inside **one process only**. 10 app servers = up to 10 queries.
- 👎 If the one loader fails, all waiters get the same error.

**Across many servers, add one of:**

1. Redis lock: `SET lock NX PX 5000`. Only the winner loads.
2. Early refresh: reload a bit before TTL ends.
3. TTL *jitter*: add random seconds so keys don't all expire together.

**Try it:** open the Cache stampede tab. Click Without coalescing (20 queries), then With coalescing (1 query, 19 shared).

---

## 8. LRU eviction (browser-only simulation)

**Labelled "simulated" in the UI.** This runs in the browser, not real Redis.

**What it does:** pretend cache holds 3 keys. Insert a, b, c, d → `a` gets kicked out (least recently used). Touch `b` first → `b` is safe, the next oldest goes instead.

**Real Redis does this** when memory is full, if you set `maxmemory` and a `maxmemory-policy`:

| Policy | Kicks out | Use when |
|---|---|---|
| `allkeys-lru` | least recently used | pure cache, good default |
| `allkeys-lfu` | least frequently used | a few keys always hot |
| `volatile-lru` | LRU, but only keys with TTL | mix of cache + permanent keys |
| `noeviction` | nothing, errors instead | Redis is your database, not a cache |

Trade-off: LRU is simple, but one big scan can push out hot keys. LFU resists that, but adapts slower when traffic changes.

**Try it:** open the LRU eviction tab. Click Insert sample keys, then Access key-b, and watch which key gets kicked out.

This lab does not set `maxmemory`. The sim is just for learning.

---

## 9. SCAN, never KEYS

To list or clear cache keys, the code uses `SCAN` (`scan_iter`). Never `KEYS *`.

- `KEYS *` walks every key in one go. Redis is *single-threaded*, so everything else waits. On a big production Redis, that is an outage.
- `SCAN` walks in small batches. Other commands run in between.

`make test` fails the build if `.keys(` appears in `server/app`. Rule enforced by a grep, not by memory.

---

## 10. Where you'd use this for real

1. **Product catalog / listings** (this lab): cache-aside, TTL of minutes, coalescing on hot keys.
2. **User profile / settings:** write-through, so the read after save is fresh.
3. **Homepage, feed, leaderboard:** cache-aside, short TTL, jitter, coalescing. Big stampede risk.
4. **Prices / stock:** short TTL + invalidate on write. At checkout, always re-check Postgres. Never trust cache for money.
5. **Sessions, rate-limit counters:** Redis as the main store, not a cache. `noeviction`, no DB behind it.

**When NOT to cache:**

- Data written more often than read.
- Data that must be 100% correct every time (bank balance at payment).
- Data that is cheap to compute anyway.

---

## 11. Limits of this lab (good interview talking points)

1. **One key holds the whole product list.** Any write invalidates everything. Real systems cache per item (`product:{id}`) or per page.
2. **Counters, the stale flag and `_inflight` live in app memory.** Restart wipes them. Two app copies would not share them.
3. **Latency numbers are local.** Real network makes the hit/miss gap bigger.
4. **LRU is a browser sim.** Real eviction needs `maxmemory` config.
5. **Write-behind is not built.** Only cache-aside and write-through.

---

## 12. API cheat sheet

| Method + path | Does |
|---|---|
| `GET /api/products` | Read (hit or miss) |
| `POST /api/products` | Create product |
| `PUT /api/products/{id}` | Update product |
| `DELETE /api/products/{id}` | Delete product |
| `POST /api/settings/ttl` | Set TTL (1–86400) |
| `POST /api/settings/cache-mode` | Cache-aside or write-through |
| `GET /api/cache` / `DELETE /api/cache` | Inspect / clear cache keys |
| `GET /api/stats` | Hits, misses, DB reads/writes |
| `POST /api/demo/stale-cache` | Break: update Postgres only |
| `POST /api/demo/fix-stale-cache` | Fix: DEL the key |
| `POST /api/demo/cache-stampede` | 20 concurrent reads, coalesce on/off |
| `WS /ws/live` | Live state pushed every 1 s |

## 13. Make commands

| Command | Does |
|---|---|
| `make up` | Build + start app, Postgres, Redis. Waits until healthy. |
| `make down` | Stop everything **and wipe data volumes** |
| `make test` | KEYS check + all 40 tests |
| `make logs` | Follow container logs |
| `make scan` | gitleaks secret scan (run before push) |
| `make shots` | Re-take UI screenshots, fail if any are older than the code |

---

## Glossary

### Caching basics

- **Cache:** fast copy of data kept close by, so you skip the slow trip to the real source.
- **Cache hit:** the copy was there. Fast answer.
- **Cache miss:** the copy was not there. Go to the database, then save a copy.
- **Hit ratio:** hits ÷ all reads. Higher is better. 90%+ is common for read-heavy data.
- **Source of truth:** the place whose data is correct by definition. Here: PostgreSQL.

### Strategies

- **Cache-aside (lazy loading):** app checks cache first; on miss, app loads from DB and fills cache. Cache only holds what was asked for.
- **Invalidation:** deleting a cache key after the real data changes, so the next read reloads it.
- **Write-through:** on every write, update DB and cache together, so cache is always warm.
- **Write-behind (write-back):** write to cache now, DB later. Fast, but can lose data.
- **Stale data:** cache copy that no longer matches the source of truth.

### Time and memory

- **TTL (time to live):** seconds until Redis auto-deletes a key.
- **`SET key value EX n`:** Redis command: store value, expire after n seconds.
- **`DEL key`:** Redis command: delete the key now.
- **Eviction:** Redis removing keys because memory is full (not because TTL ended).
- **LRU (least recently used):** eviction rule: drop the key nobody touched for the longest time.
- **LFU (least frequently used):** eviction rule: drop the key used the fewest times.
- **`maxmemory` / `maxmemory-policy`:** Redis settings: memory cap, and which eviction rule to use when it is hit.

### Concurrency

- **Cache stampede (thundering herd):** many requests miss the same key at once and all hit the DB.
- **Coalescing / single-flight:** only one request does the slow load; the rest wait and share its result.
- **Future:** a placeholder for a result that is not ready yet. You can `await` it. Python: `asyncio.Future`. Java: `CompletableFuture`.
- **Jitter:** small random amount added to a TTL so many keys don't expire at the same second.
- **Distributed lock:** a lock stored in a shared place (like Redis `SET NX`) so only one server does a job.
- **Race condition:** bug where result depends on which of two actions finishes first.
- **async / await:** Python style for doing other work while waiting on network or disk, without threads.
- **Single-threaded (Redis):** Redis runs one command at a time. A slow command blocks all others.

### Redis commands

- **`KEYS pattern`:** lists all matching keys in one blocking pass. Dangerous in production.
- **`SCAN`:** lists keys in small batches without blocking. Safe.
- **Hash:** Redis value type holding field→value pairs. Used here for the meta key.
- **Pipeline:** send several Redis commands in one round trip.
- **`SET NX`:** set only if the key does Not eXist. Base of Redis locks.

### Code design

- **Deep module:** small interface, lots of logic hidden inside. `ProductCache` is one.
- **Interface:** everything a caller must know to use a module.
- **Seam:** a spot where you can swap what the code talks to without editing the code. `ProductStore` and `CacheStore` are seams.
- **Adapter:** a concrete thing that plugs into a seam. `RedisCacheStore` (real), `InMemoryCacheStore` (fake).
- **Fake:** a simple in-memory stand-in for a real service, used in fast tests.
- **Dependency injection:** passing things in (store, cache, clock) instead of the code creating them itself. Makes testing easy.

### Stack and tools

- **FastAPI:** Python web framework for the API.
- **Pydantic:** checks request bodies. Bad input → `400` with a clear message.
- **asyncpg:** fast async PostgreSQL driver for Python.
- **redis.asyncio:** async Redis client for Python.
- **WebSocket:** open two-way connection. Server pushes live state to the page every second (`/ws/live`).
- **Docker Compose:** runs several containers (app, Postgres, Redis) from one file.
- **pytest:** Python test runner.
- **testcontainers:** starts real Postgres/Redis in throwaway containers during tests.
- **gitleaks:** scans the repo for accidentally committed secrets.
- **CDC (change data capture):** reading the database's change log to react to every write, even ones your app did not make. Used to invalidate caches reliably.
- **Pub/sub:** publish/subscribe messaging. One service shouts "product 1 changed", every cache listener drops its copy.
