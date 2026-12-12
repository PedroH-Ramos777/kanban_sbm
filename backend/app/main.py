"""
================================================================================
main.py — Ponto de Entrada da API FastAPI (SBM Fundição)
================================================================================
Responsabilidade:
    Inicializar o aplicativo FastAPI, configurar CORS, expor `/api/health`,
    registrar todos os routers (`ops`, `painel`, `feriados` e `anexos`) e,
    quando rodando em nuvem como container único (Render/Railway com `STATIC_DIR`),
    servir também o build estático do frontend React (`/operacao` e `/tv`).
================================================================================
"""

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.config import settings
from app.routers import anexos, auth, feriados, ops, painel

app = FastAPI(
    title="API Kanban & Painel de Produção — SBM Fundição",
    description="Backend FastAPI + SSE para gestão à vista no chão de fábrica (Conde - PB).",
    version="1.0.0",
)

# Em produção via Nginx (ou container único), frontend e API ficam na mesma origem.
# O CORS abaixo garante funcionamento tranquilo em dev local ou domínios extras.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Registro das rotas da aplicação
app.include_router(auth.router)
app.include_router(ops.router)
app.include_router(anexos.router)
app.include_router(painel.router)
app.include_router(feriados.router)


@app.get("/api/health", tags=["Sistema"])
def healthcheck():
    """Endpoint simples usado para checar se a API está no ar."""
    return {
        "status": "ok",
        "timezone": settings.TZ,
        "dias_uteis_atencao": settings.DIAS_UTEIS_ATENCAO,
    }


# ------------------------------------------------------------------------------
# Modo Container Único (Nuvem — Railway / Render)
# Quando STATIC_DIR existir (ex.: /app/static gerado no Dockerfile raiz), o
# próprio FastAPI entrega os arquivos estáticos e o fallback SPA (/operacao, /tv).
# Em Docker Compose local (Nginx separado), essa pasta não existe e nada muda.
# ------------------------------------------------------------------------------
STATIC_DIR = Path(os.environ.get("STATIC_DIR", "/app/static"))
if STATIC_DIR.is_dir() and (STATIC_DIR / "index.html").is_file():
    STATIC_ROOT = STATIC_DIR.resolve()
    INDEX_HTML = STATIC_ROOT / "index.html"

    @app.get("/{caminho_completo:path}", include_in_schema=False)
    def servir_frontend_spa(caminho_completo: str):
        if caminho_completo == "api" or caminho_completo.startswith("api/"):
            raise HTTPException(status_code=404, detail="Endpoint não encontrado.")

        if caminho_completo:
            candidato = (STATIC_ROOT / caminho_completo).resolve()
            if STATIC_ROOT in candidato.parents and candidato.is_file():
                return FileResponse(candidato)

        return FileResponse(INDEX_HTML)
