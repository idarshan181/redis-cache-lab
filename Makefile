.PHONY: up down test dev scan hooks

up:
	docker compose up -d --wait

down:
	docker compose down -v

test:
	cd server {{TEST_CMD}}{{TEST_CMD}} uv run --extra test pytest

dev:
	cd server {{DEV_CMD}}{{DEV_CMD}} uv run python -m app

scan:
	gitleaks detect --no-banner --redact

hooks:
	git config core.hooksPath .githooks
