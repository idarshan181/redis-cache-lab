# Working rules for Claude in this repo

This is a learning project. The goal is that Darshan understands the mechanism, not just that it works.

- Read docs/BRIEF.md and PLAN.md before changing code.
- Follow the five steps in order: read the source, tests first, build the core, make it visible, break it.
- The core algorithm in server/ is the part to learn. On "I implement" concepts, review and explain; do not write the core unless asked. On "Claude implements" concepts, write it, then explain every non-obvious line.
- Put the core behind a small interface. Every external dependency (database, cache, clock, network) sits behind a seam with two adapters: the real one and an in-memory fake. Fast tests run on the fakes; integration tests use the real ones.
- The visualiser in viz/ is scaffolding. Build it freely.
- When a test fails, explain which rule of the algorithm was broken before proposing a fix.
- Ports: API 8008, visualiser 5108, Postgres 5508, Redis 6308. Never use host port 5432.
- docs/BRIEF.md was written for native Windows. This repo runs in WSL with `make`. Where the brief disagrees on shell, ports or Postgres version, this file wins.
- This repo shares nothing with other projects. Do not import from or reference sibling folders.
- Everything runs locally. No hosted databases or paid services.
- Never commit .env. Run `make scan` before pushing.
