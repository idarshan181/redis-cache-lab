# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

One user: Darshan, learning how caching works by building and breaking it. He sits at a laptop with the page open next to the code and clicks through the brief's click flow, predicting each result before he clicks. Nobody else is the audience; the page does not need to explain itself to strangers.

## Product Purpose

A local lab that makes cache-aside and write-through visible: hit, miss, TTL expiry, invalidation, write-through, a stale cache and a cache stampede. Success is that every click produces a state change he can see, trace and compare with his prediction.

## Positioning

It is wired to a real FastAPI backend with real Redis 7 and Postgres 18 in Docker, so every number on screen is a real counter, a real TTL or a real query, not an animation of a story.

## Operating Context

- Run with `make up`; served at `localhost:8008` on the same port as the API.
- Live data arrives over `/ws/live` once a second and after every change; actions call the REST endpoints in `docs/BRIEF.md`.
- Used alongside `PLAN.md`, where he writes predictions before clicking and results after.

## Capabilities and Constraints

- Vanilla HTML, CSS and JS in `viz/`, no build step and no framework.
- Layout, labels, panels and the click flow (steps 1–8) come from `docs/BRIEF.md` sections "Screen", "Animations" and "Click flow". Element ids used by `viz/app.js` must keep working.
- The LRU eviction panel is a browser-only simulation and must say so.

## Brand Commitments

Title "Redis Cache Lab", subtitle "Cache-aside · Write-through · Live PostgreSQL + Redis".

## Evidence on Hand

Live data from the running stack: five seed products, real hit/miss counters, TTLs, SQL text and stampede results. No other content exists; do not invent any.

## Product Principles

1. Cause before decoration: every visual change answers "what just happened, and where".
2. The request path and the counters share top billing; both must be readable at a glance after each click.
3. Everything is traceable afterwards: a log line or counter for every action.
4. Real values only; never fake a number or a state.

## Accessibility & Inclusion

From the brief's visualiser rules: light background, dark text, one accent colour for "the thing that just happened"; minimum text 14 px; key numbers 28 px or larger; state changes animate 300–600 ms and respect `prefers-reduced-motion`; one column under 600 px.
