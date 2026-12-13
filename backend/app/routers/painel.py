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

from app.config import settings
from app.database import get_db
from app.models import Feriado, OrdemProducao, StatusMacro
from app.realtime import (
    INTERVALO_HEARTBEAT_SEGUNDOS,
    formatar_sse,
    gerenciador_sse,
)
from app.routers.ops import carregar_feriados
from app.schemas import FeriadoResponse, PainelSnapshotResponse, PainelTVResponse
from app.services import agora_local, hoje_local, montar_op_response, montar_painel_tv

router = APIRouter(prefix="/api/painel", tags=["Painel TV"])


@router.get("", response_model=PainelSnapshotResponse)
def obter_snapshot_painel(db: Session = Depends(get_db)):
    """
    Endpoint leve de sincronização e keep-alive (polling de 30s da Etapa 5).
    Retorna todas as OPs (FAZER, FAZENDO e FEITO), feriados cadastrados e o
    limiar de atenção para alimentar o cache offline resiliente da TV.
    """
    todas_ops = (
        db.query(OrdemProducao)
        .options(
            joinedload(OrdemProducao.itens),
            joinedload(OrdemProducao.etapas),
            joinedload(OrdemProducao.anexos),
        )
        .order_by(OrdemProducao.data_entrega.asc(), OrdemProducao.id.asc())
        .all()
    )
    lista_feriados = db.query(Feriado).order_by(Feriado.data.asc()).all()
    conjunto_feriados = {f.data for f in lista_feriados}
    hoje = hoje_local()

    return PainelSnapshotResponse(
        atualizado_em=agora_local(),
        dias_uteis_atencao=settings.DIAS_UTEIS_ATENCAO,
        feriados=[FeriadoResponse.model_validate(f) for f in lista_feriados],
        ordens=[
            montar_op_response(op, conjunto_feriados, data_referencia=hoje)
            for op in todas_ops
        ],
    )


@router.get("/tv", response_model=PainelTVResponse)
def obter_dados_painel_tv(db: Session = Depends(get_db)):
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
async def stream_painel_tv(request: Request):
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
