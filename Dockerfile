FROM python:3.12-slim

# Настройки окружения
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_NO_CACHE=1 \
    NODE_OPTIONS="--max-old-space-size=1024" \
    PORT=10000 \
    REFLEX_REDIS_URL=redis://localhost

WORKDIR /app

# Устанавливаем uv, Caddy (веб-сервер) и Redis (для сессий)
RUN pip install --no-cache-dir uv && \
    apt-get update && apt-get install -y --no-install-recommends \
    curl \
    unzip \
    caddy \
    redis-server \
    && rm -rf /var/lib/apt/lists/*

# Копируем файл зависимостей
COPY requirements.txt ./
# Устанавливаем зависимости через uv (или pip)
RUN uv pip install --system -r requirements.txt
# Копируем остальной код проекта
COPY . .

# Аргументы для сборки (Render подставит свой URL)
ARG API_URL=http://localhost:10000
ENV REFLEX_API_URL=${API_URL}

# --- ИСПРАВЛЕНИЕ БАГА VITE (Docker IPv6 vs IPv4) ---
RUN find .web -name "vite.config.js" -exec sed -i 's/host: "localhost"/host: "127.0.0.1"/g' {} \; || true

# Собираем фронтенд (без reflex init, так как проект уже готов)
RUN uv run reflex export --frontend-only --no-zip

# Настраиваем Caddy для раздачи статики и проксирования бэкенда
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

# Копируем собранный фронтенд в папку для Caddy
RUN mkdir -p /srv && cp -r .web/build/client/* /srv/

EXPOSE $PORT

# Запускаем Redis, Caddy и бэкенд Reflex
CMD redis-server --daemonize yes && caddy start && uv run reflex run --env prod --backend-only