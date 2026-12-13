# ==============================================================================
# backend/Dockerfile — Imagem Python 3.12 + FastAPI + Alembic
# ==============================================================================

FROM python:3.12-slim

WORKDIR /app

# Evita geração de arquivos .pyc e garante logs imediatos no `docker compose logs`
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia configurações de migração (Alembic) e o código da aplicação
COPY alembic.ini .
COPY ./alembic ./alembic
COPY ./app ./app

RUN mkdir -p /app/storage/pdfs /app/storage/logos

EXPOSE 8000

# Ao iniciar o container: aplica migrações pendentes, garante feriados e sobe a API.
# Usa `${PORT:-8000}` para suportar Docker Compose (8000) e nuvem (Railway/Render).
CMD ["sh", "-c", "alembic upgrade head && python -m app.seed && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
