# ==============================================================================
# Dockerfile (Raiz) — Deploy Unificado na Nuvem (Railway / Render)
# ==============================================================================
# Compila o frontend React e entrega tudo (API FastAPI + Frontend SPA + SSE)
# em um único serviço Web ouvindo na porta `$PORT` fornecida pela nuvem.
#
# Para rodar localmente na fábrica, continue usando `docker-compose.yml`
# (que mantém os containers separados db + backend + nginx).
# ==============================================================================

FROM node:22-alpine AS frontend-build
WORKDIR /frontend
COPY frontend/package*.json ./
RUN if [ -f package-lock.json ]; then npm ci; else npm install; fi
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV STATIC_DIR=/app/static
ENV STORAGE_PDF_DIR=/app/storage/pdfs
ENV STORAGE_LOGO_DIR=/app/storage/logos
ENV TZ=America/Fortaleza

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/alembic.ini .
COPY backend/alembic ./alembic
COPY backend/app ./app
COPY --from=frontend-build /frontend/dist /app/static

RUN mkdir -p /app/storage/pdfs /app/storage/logos

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && python -m app.seed && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
