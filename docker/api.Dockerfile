# The demo app in one image: the built web page + the FastAPI server.
# Build and run with `make app` (docker compose --profile app up -d --build).
# Spark is not used here: the app only reads MongoDB and PostgreSQL.

# --- 1. Build the web page (web/ -> /web/dist) -----------------------------------------
FROM node:22-alpine AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# --- 2. Python app ---------------------------------------------------------------------
FROM python:3.12-slim AS app
COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PATH=/app/.venv/bin:$PATH

# Dependencies first (cached until uv.lock changes), then our package. pyspark is left out
# (~470 MB): the API must never import it, and this image enforces that.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-install-project --no-install-package pyspark
COPY src/ src/
RUN uv sync --frozen --no-install-package pyspark
COPY --from=web /web/dist web/dist

ENV API_HOST=0.0.0.0 API_PORT=8000
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/openapi.json')"
CMD ["python", "-m", "nycstay.api"]
