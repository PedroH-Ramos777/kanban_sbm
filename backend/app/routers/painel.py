"""
================================================================================
routers/painel.py — Endpoints do Painel TV (/tv) e Stream SSE
================================================================================
Responsabilidade:
    1. `GET /api/painel/tv`: fornecer todas as OPs ativas (`a_iniciar` e
       `em_producao`) ordenadas por urgência + contadores do topo da TV.
    2. `GET /api/painel/stream`: manter conexão SSE aberta com a TV para
       recarregar os dados no exato instante em que a operação alterar algo.
================================================================================
"""

import asyncio

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from app.auth import exigir_acesso_leitura_tv
from app.database import get_db
from app.models import OrdemProducao, StatusMacro
from app.realtime import (
    INTERVALO_HEARTBEAT_SEGUNDOS,
    formatar_sse,
    gerenciador_sse,
)
from app.routers.ops import carregar_feriados
from app.schemas import PainelTVResponse
from app.services import montar_painel_tv

router = APIRouter(prefix="/api/painel", tags=["Painel TV"])


@router.get("/tv", response_model=PainelTVResponse)
def obter_dados_painel_tv(
    _acesso: None = Depends(exigir_acesso_leitura_tv),
    db: Session = Depends(get_db),
):
    """
    Retorna apenas OPs não concluídas, ordenadas por `data_entrega ASC`
    (ordens atrasadas aparecem sempre no topo).
    """
    ops_ativas = (
        db.query(OrdemProducao)
        .options(
            joinedload(OrdemProducao.itens),
            joinedload(OrdemProducao.etapas),
            joinedload(OrdemProducao.anexos),
        )
        .filter(OrdemProducao.status_macro != StatusMacro.CONCLUIDA.value)
        .order_by(OrdemProducao.data_entrega.asc(), OrdemProducao.id.asc())
        .all()
    )
    feriados = carregar_feriados(db)
    return montar_painel_tv(ops_ativas, feriados)


@router.get("/stream")
async def stream_painel_tv(
    request: Request,
    _acesso: None = Depends(exigir_acesso_leitura_tv),
):
    """
    Stream contínuo Server-Sent Events (SSE) consumido pelo `EventSource` da TV.
    Os headers abaixo impedem cache e buffering no Nginx da fábrica.
    """

    async def gerador_eventos():
        async with gerenciador_sse.conectar() as fila:
            # Evento inicial confirmando que a TV conectou com sucesso
            yield formatar_sse("conectado", {"mensagem": "Painel TV conectado ao tempo real."})

            while True:
                if await request.is_disconnected():
                    break

                try:
                    mensagem = await asyncio.wait_for(
                        fila.get(),
                        timeout=INTERVALO_HEARTBEAT_SEGUNDOS,
                    )
                    yield mensagem
                except asyncio.TimeoutError:
                    # Comentário SSE silencioso apenas para manter o socket TCP ativo
                    yield ": keepalive\n\n"

    return StreamingResponse(
        gerador_eventos(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            # Essencial para o Nginx entregar os eventos imediatamente sem segurar em buffer
            "X-Accel-Buffering": "no",
        },
    )
