.PHONY: up down test dev scan hooks logs

up:
	docker compose up -d --build --wait

down:
	docker compose down -v

test:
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
