# 1) bundle du site (même origine que l'API: /api est relatif, pas de VITE_API_URL)
FROM node:24-alpine AS web
# le build tourne sur le serveur Coolify (3,8 Go de RAM): plafonner la mémoire de node
ENV NODE_OPTIONS=--max-old-space-size=1024
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

# 2) API + site
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 BUILDER_DB=/data/builder.db
# curl: la vérification de santé de Coolify en a besoin (sans curl ni wget le déploiement est annulé)
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY core ./core
COPY api ./api
COPY data/catalog.json data/sales.json ./data/
COPY data/legends-source ./data/legends-source
COPY --from=web /web/dist ./web/dist
RUN useradd -r -u 10001 app && mkdir -p /data && chown -R app /app /data
USER app
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD curl -fsS http://127.0.0.1:8000/api/health || exit 1
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
