.PHONY: up down test dev scan hooks logs shots

up:
	docker compose up -d --build --wait

down:
	docker compose down -v

test:
	! grep -n '5432:' compose.yaml  # host port 5432 stays free
	! grep -rnE '\.keys\(' server/app
	cd server && uv run --extra test pytest

logs:
	docker compose logs -f app

dev:
	cd server && uv run python -m app

scan:
	gitleaks detect --no-banner --redact

hooks:
	git config core.hooksPath .githooks

# Design review screenshots into .impeccable/review/ (needs make up and IMPECCABLE_BROWSER).
# Fails if any PNG there is older than the newest viz/ file.
shots:
	cd tools/shots && npm install --silent --no-audit --no-fund && node shots.js
	@newest=$$(ls -t viz/*.html viz/*.css viz/*.js | head -1); \
	stale=$$(find .impeccable/review -name '*.png' ! -newer "$$newest"); \
	if [ -n "$$stale" ]; then echo "Older than $$newest (recapture or delete):"; echo "$$stale"; exit 1; fi; \
	echo "All screenshots newer than $$newest"
