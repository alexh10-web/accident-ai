FROM python:3.12-slim

# Устанавливаем uv для быстрой установки зависимостей
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Устанавливаем Caddy и Redis
RUN apt-get update -y && apt-get install -y caddy redis-server && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Копируем файлы проекта
COPY . .

# Устанавливаем Python-зависимости
RUN pip install -r requirements.txt

# Принудительно указываем хост для Vite (исправление бага Docker)
RUN find .web -name "vite.config.js" -exec sed -i 's/host: "localhost"/host: "127.0.0.1"/g' {} \; || true
RUN reflex export --frontend-only --no-zip

# Создаем конфигурацию Caddy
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

ENV PORT=10000
EXPOSE $PORT

# Запускаем всё
CMD redis-server --daemonize yes && caddy start && reflex run --env prod --backend-only