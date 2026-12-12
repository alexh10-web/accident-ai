FROM python:3.12-slim

ARG PORT=10000
ARG API_URL
ENV PORT=$PORT
ENV REFLEX_API_URL=${API_URL:-http://localhost:$PORT}
ENV REFLEX_REDIS_URL=redis://localhost

RUN apt-get update -y && apt-get install -y caddy redis-server && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . .

RUN pip install -r requirements.txt
RUN reflex init --template blank
RUN reflex export --frontend-only --no-zip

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

RUN mkdir -p /srv && cp -r .web/_static/* /srv/

EXPOSE $PORT
CMD redis-server --daemonize yes && caddy start && reflex run --env prod --backend-only