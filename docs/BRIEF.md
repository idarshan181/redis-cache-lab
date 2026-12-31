# 08 — Redis cache lab: hit, miss, TTL, invalidation, stampede

Read [README.md](README.md) first; it sets the environment, layout, build steps and visualiser rules.

**Detail level: reference repo.** Behaviour below was read from a public demo (Python + FastAPI). Build it from this brief in Java; do not copy the reference code.

## What it shows

The first request misses and lights the path Client → API → Redis → API → PostgreSQL → API → Redis → API → Client; the second is a hit that never touches Postgres. A key's TTL counts down to expiry. Updating a row invalidates the key. Twenty requests on a cold cache hit the database twenty times, or once with request coalescing.

## Stack

- Java 21, Spring Boot 3 (web, websocket, jdbc), Maven.
- Redis 7 via Lettuce (Spring Data Redis `StringRedisTemplate`), Postgres 16 via `JdbcTemplate`.
- Docker compose: `postgres` (`127.0.0.1:5432`, user/db `cachelab`), `redis` (`127.0.0.1:6379`). The API runs on the host with `mvn spring-boot:run`.
- Viz: vanilla HTML/JS/CSS served by Spring.

## Data

`products(id serial pk, name varchar(255) not null, price numeric(12,2) not null, description text default '')`. Seed: Chef knife 2400.00 "Eight-inch stainless blade"; Skillet 1850.00 "Pre-seasoned cast iron pan"; Stand mixer 8900.00 "Five-litre steel bowl"; Stock pot 2600.00 "Twelve-litre pot with lid"; Kitchen scale 950.00 "Reads to one gram".

Redis: key `cachelab:products:all` = JSON array of products, `SET … EX <ttl>`. Meta hash `cachelab:meta:products:all` with `created_at` and `last_accessed_at`, given the same TTL so it expires with the key. List and clear keys with `SCAN`, never `KEYS`.

App state (in memory, one process): `ttl` (default 60 s), `mode` (`cache-aside` | `write-through`), counters (total, ok, failed requests; hits; misses; db reads; db writes), `last_sql`, `stale` flag, activity log (newest first, keep 80).

## Rules (unit-test these)

**Read** `GET /api/products`:
- Hit → return the cached list; `source: redis`, `cache_status: hit`, path `client, api, redis, api, client`. Log "GET /api/products → CACHE HIT".
- Miss → query Postgres (`SELECT id, name, price, description FROM products ORDER BY id`), SET with TTL; `source: postgres`, `cache_status: miss`, path `client, api, redis, api, postgres, api, redis, api, client`. Logs "CACHE MISS", "PostgreSQL queried → N records", "Redis SET → products:all (TTL Ns)".
- Stale flag set and key present → return the cached list with `stale: true`, log "CACHE HIT (stale)".

**Write** (POST, PUT, DELETE product): update Postgres first, then:
- cache-aside → DEL the key; `cache_status: invalidated`; log "Redis DEL → products:all (invalidation)".
- write-through → re-read from Postgres and SET with TTL; `cache_status: written-through`; log "Redis SET → products:all (write-through)". If the SET fails, fall back to DEL and say so in the log.
- Either way clear the stale flag. Path `client, api, postgres, api, redis, api, client`.

**Stampede** `POST /api/demo/cache-stampede {coalesce, count 1–50 = 20}`: DEL the key, fire `count` concurrent reads with a 150 ms simulated DB delay. With coalesce, a `ConcurrentHashMap<String, CompletableFuture<List<Product>>>` lets one loader run and the rest wait on it. Return `{coalesce, total_requests, cache_misses, postgres_queries, served_from_shared_fetch, elapsed_ms}`. Expect about 20 queries without coalescing and exactly 1 with it.

**Stale demo** `POST /api/demo/stale-cache {product_id = 1, new_price = 9999}`: if the key is not cached, read once to prime it; then update the price in Postgres only and set the stale flag. Return `{postgres_product, redis_cached_product, stale: true}`. `POST /api/demo/fix-stale-cache` DELs the key and clears the flag.

## Backend contract

| Method | Path | Notes |
|---|---|---|
| GET | `/api/products` | read rules above; `{data, source, cache_status, response_time_ms, cache_key, path, stale}` |
| POST | `/api/products` | `{name 1–255, price > 0, description?}`; 400 with field errors |
| PUT | `/api/products/{id}` | `{name?, price?}`; at least one field; 404 if missing |
| DELETE | `/api/products/{id}` | 404 if missing |
| GET | `/api/cache` | `{entries:[{key, value, ttl_seconds, created_at, last_accessed_at}], key_count, memory:{used, peak}, hits, misses}` |
| DELETE | `/api/cache` | delete every `cachelab:*` key; log "CACHE CLEARED" (keep the activity log) |
| GET | `/api/stats` | requests, cache (hits, misses, keys, ttl, mode), database (records, reads, writes, last_sql), connections, stale, last 30 log lines |
| POST | `/api/settings/ttl` | `{ttl 1–86400}` |
| POST | `/api/settings/cache-mode` | `{mode}`; 400 on unknown |
| POST | `/api/demo/stale-cache`, `/api/demo/fix-stale-cache`, `/api/demo/cache-stampede` | as above |
| WS | `/ws/live` | `{stats, cache, products}` on connect, every 1 s, and after each change |

## Screen

Title "Redis Cache Lab", subtitle "Cache-aside · Write-through · Live PostgreSQL + Redis". Light page.

- **Top controls**: "Cache mode" (Cache-aside / Write-through), "TTL" (10 s, 30 s, 60 s, Custom → number input 1–86400), "Advanced demos" (Stale cache, Cache stampede, LRU eviction). Each change shows a short confirmation ("TTL set to 10 s") or the error.
- **Flow strip**: four nodes CLIENT → API → REDIS → POSTGRESQL, and a sentence below: "Cache HIT — served from Redis", "Cache MISS — PostgreSQL loaded, Redis populated", "Write — PostgreSQL updated, cache invalidated", "Write — PostgreSQL updated, cache rewritten", "Cache cleared".
- Three columns (one column on phone, in the order Client, Redis, PostgreSQL):
  - **Client / API**: status badge (Idle, GET…, Cache hit, Cache miss, Error); buttons "GET DATA" (primary), "ADD RECORD", "UPDATE RECORD", "DELETE RECORD", "RESET REDIS CACHE"; "Request information" (Method, Endpoint, Status, Source pill REDIS/POSTGRES, Latency); "Request statistics" (Total, Success, Failed, Cache hits, Cache misses); "Request history" coloured by kind; red banner "STALE CACHE DETECTED" with "FIX".
  - **Redis cache**: connection badge; large HIT (green) or MISS (purple) badge; Keys, Hits, Misses, Memory; key cards with `Key: products:all`, the JSON value, and `TTL: Ns` with a shrinking bar, `Created`, `Last access`. Empty: "No cached entries". Cards slide in on create and fade out on delete or expiry.
  - **PostgreSQL**: connection badge; Records, Reads, Writes; table ID, Product, Price, Description (changed row flashes); "Query log" with the last SQL.
- **Product dialog** (Add / Update / Delete), with "Prefill random sample" on Add. Inline validation; Save stays disabled until valid. Errors show inside the dialog.
- **Advanced panel**:
  - Stale cache: text "Updates PostgreSQL without touching Redis, so the next GET serves old data." Button "Simulate stale cache".
  - Cache stampede: "20 concurrent GETs on a cold cache." Buttons "Without coalescing" and "With coalescing"; result as two big numbers, "DB queries" and "Served from shared fetch", with a bar for each run so both runs compare side by side.
  - LRU eviction (browser-only simulation, labelled so): capacity 1–8 (default 3), "Insert sample keys" (a, b, c, d → evicts a at capacity 3), "Access key-b" (touches b, inserts e, evicts the least recent). Key bar shows recency order; the evicted key fades out.

## Animations

Path nodes light in order 72 ms apart, REDIS green on a hit; the touched panel's border glows for 320 ms; everything clears 400 ms after the last step. TTL text and bar update every second from the WebSocket.

## Click flow

1. Load → WS fills stats, five products, connection badges. Reconnect after 1.5 s on drop.
2. GET DATA → MISS, Postgres lights, key card slides in. Again → HIT, Postgres stays dark.
3. UPDATE RECORD → dialog → Save → "Write — … invalidated", key card fades out → GET DATA → MISS with new data.
4. TTL 10 s → GET DATA → bar empties → card fades out at 0 → GET DATA → MISS.
5. Write-through → update → card stays, value changes → GET DATA → HIT with the new value.
6. Stale cache → banner; Postgres shows 9999 while GET returns the old price → FIX → next GET is a fresh MISS.
7. Stampede without, then with coalescing → 20 vs 1 DB queries.
8. Any failure → Request information shows the status; Status badge "Error"; dialog errors stay in the dialog.

## Walkthrough: check you understand it

GET (miss) → GET (hit) → update (invalidated) → GET (miss) → TTL 10 s countdown to expiry → stale cache and fix → stampede 20 vs 1.

## Run (PowerShell)

```powershell
Copy-Item .env.example .env
docker compose up -d
mvn spring-boot:run
Start-Process http://localhost:8000
```

If ports 5432 or 6379 are taken by a local install, change the host ports in `.env`.

## Acceptance checks

- Unit tests with Testcontainers (Redis + Postgres): miss then hit; write in cache-aside DELs the key; write in write-through rewrites it; TTL expiry gives a miss; stale demo primes the key when cold.
- Stampede test: coalesced run makes exactly 1 DB query for 20 requests; uncoalesced makes more than 1.
- Validation tests: empty name, price ≤ 0, empty PUT body → 400.
- Clearing the cache uses `SCAN`; no `KEYS` call exists in the code.
