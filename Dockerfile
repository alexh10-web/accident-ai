# Используем официальный образ Python
FROM python:3.12-slim

# Render ожидает порт 10000
ARG PORT=10000
ARG API_URL
ENV PORT=$PORT
ENV REFLEX_API_URL=${API_URL:-http://localhost:$PORT}
ENV REFLEX_REDIS_URL=redis://localhost

# Устанавливаем Caddy (веб-сервер) и Redis
RUN apt-get update -y && apt-get install -y caddy redis-server && rm -rf /var/lib/apt/lists/*

# Устанавливаем bun (менеджер пакетов для фронтенда)
COPY --from=oven/bun:1 /usr/local/bin/bun /usr/local/bin/bun

WORKDIR /app

# Копируем файлы проекта
COPY . .

# Устанавливаем Python-зависимости
RUN pip install -r requirements.txt
# Собираем фронтенд (с принудительным указанием хоста для Docker)
RUN find .web -name "vite.config.js" -exec sed -i 's/host: "localhost"/host: "127.0.0.1"/g' {} \; || true
RUN REFLEX_SSR=false reflex export --frontend-only --no-zip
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

# Перемещаем собранный фронтенд
RUN mkdir -p /srv && cp -r .web/_static/* /srv/

EXPOSE $PORT

# Запускаем Redis, Caddy и бэкенд
CMD redis-server --daemonize yes && caddy start && reflex run --env prod --backend-only