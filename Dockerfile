# =======================================================================
# 1. СТАДИЯ СБОРКИ (BUILDER)
# =======================================================================
FROM python:3.13-slim AS builder

# Устанавливаем uv для быстрой установки зависимостей
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Копируем файл зависимостей и устанавливаем их в виртуальное окружение
COPY requirements.txt .
RUN uv venv && uv pip install -r requirements.txt

# Копируем весь остальной код проекта
COPY . .

# Переменные окружения для сборки
ARG PORT=10000
ARG API_URL
ENV PORT=$PORT
ENV REFLEX_API_URL=${API_URL:-http://localhost:$PORT}

# --- ИСПРАВЛЕНИЕ БАГА VITE В DOCKER ---
# Принудительно меняем localhost на 127.0.0.1 в конфиге Vite,
# чтобы избежать ошибки ECONNREFUSED (IPv6 vs IPv4)
RUN find .web -name "vite.config.js" -exec sed -i 's/host: "localhost"/host: "127.0.0.1"/g' {} \; || true

# Собираем фронтенд (используем uv run, чтобы команда нашлась)
RUN uv run reflex export --frontend-only --no-zip

# =======================================================================
# 2. ФИНАЛЬНЫЙ ОБРАЗ (ДЛЯ ЗАПУСКА)
# =======================================================================
FROM python:3.13-slim

ARG PORT=10000
ENV PORT=$PORT
ENV REFLEX_REDIS_URL=redis://localhost
ENV PYTHONUNBUFFERED=1
# Добавляем виртуальное окружение в PATH
ENV PATH="/app/.venv/bin:$PATH"

# Устанавливаем Caddy (веб-сервер) и Redis
RUN apt-get update -y && apt-get install -y caddy redis-server && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Копируем виртуальное окружение и собранный фронтенд из builder-этапа
COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/.web/_static /app/.web/_static
COPY --from=builder /app /app

# Создаем конфигурацию Caddy для проксирования запросов к бэкенду
RUN cat > Caddyfile <<EOF
:{\$PORT}
encode gzip
@backend_routes path /_event/* /ping /_upload /_upload/*
handle @backend_routes {
    reverse_proxy localhost:8000
}
root * /srv
route {
    try_files {path} {path}/ /404.html
    file_server
}
EOF

# Перемещаем собранный фронтенд в папку для Caddy
RUN mkdir -p /srv && cp -r .web/_static/* /srv/

EXPOSE $PORT

# Запускаем Redis, Caddy и бэкенд Reflex
CMD redis-server --daemonize yes && caddy start && reflex run --env prod --backend-only