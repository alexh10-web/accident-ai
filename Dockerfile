# Single-container Reflex deployment for services like Render
ARG PORT=10000
ARG API_URL
FROM python:3.13-slim AS builder
ENV UV_COMPILE_BYTECODE=1 UV_NO_CACHE=1 PATH="/app/.venv/bin:$PATH"
COPY requirements.txt .
RUN uv venv && uv pip install -r requirements.txt
COPY . .
ARG PORT API_URL
# Ключевой момент: используем официальный экспорт с правильной конфигурацией
RUN REFLEX_API_URL=${API_URL:-http://localhost:$PORT} reflex export --frontend-only --no-zip

# Final image
FROM python:3.13-slim
ARG PORT
ENV PATH="/app/.venv/bin:$PATH" PORT=$PORT REFLEX_REDIS_URL=redis://localhost PYTHONUNBUFFERED=1
RUN adduser --disabled-password --gecos "" --home /app reflex && chown reflex /app
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/.web/_static /app/.web/_static
COPY --from=builder /app /app
USER reflex
EXPOSE $PORT
# Запускаем Redis, Caddy и бэкенд
RUN apt-get update -y && apt-get install -y caddy redis-server && rm -rf /var/lib/apt/lists/*
CMD redis-server --daemonize yes && caddy start && reflex run --env prod --backend-only