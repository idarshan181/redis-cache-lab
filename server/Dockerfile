FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /srv
COPY server/pyproject.toml .
RUN uv pip install --system -r pyproject.toml
COPY server/app app
COPY viz viz
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8008"]
