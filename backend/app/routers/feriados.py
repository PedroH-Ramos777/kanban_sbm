"""
================================================================================
routers/feriados.py — Endpoints para Consulta e Cadastro de Feriados
================================================================================
Responsabilidade:
    Permitir visualizar, adicionar e remover feriados (nacionais, Paraíba,
    Conde-PB ou recessos da fábrica) pela tela `/operacao` sem precisar abrir
    o banco de dados manualmente.
================================================================================
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.auth import exigir_acesso_leitura_tv, exigir_admin
from app.database import get_db
from app.models import Feriado
from app.realtime import gerenciador_sse
from app.schemas import FeriadoCreate, FeriadoResponse

router = APIRouter(prefix="/api/feriados", tags=["Feriados"])


@router.get("", response_model=list[FeriadoResponse])
def listar_feriados(
    _acesso: None = Depends(exigir_acesso_leitura_tv),
    db: Session = Depends(get_db),
):
    """Lista todos os feriados cadastrados em ordem cronológica."""
    return db.query(Feriado).order_by(Feriado.data.asc()).all()


@router.post("", response_model=FeriadoResponse, status_code=status.HTTP_201_CREATED)
def cadastrar_feriado(
    payload: FeriadoCreate,
    _admin=Depends(exigir_admin),
    db: Session = Depends(get_db),
):
    """Cadastra uma nova data de feriado e notifica a TV para recalcular prazos."""
    existente = db.get(Feriado, payload.data)
    if existente:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Já existe um feriado cadastrado em {payload.data.strftime('%d/%m/%Y')}: {existente.descricao}",
        )

    novo = Feriado(data=payload.data, descricao=payload.descricao)
    db.add(novo)
    db.commit()
    db.refresh(novo)

    gerenciador_sse.publicar("feriados_atualizados", {"data": payload.data.isoformat()})
    return novo


@router.delete("/{data_feriado}", status_code=status.HTTP_204_NO_CONTENT)
def remover_feriado(
    data_feriado: date,
    _admin=Depends(exigir_admin),
    db: Session = Depends(get_db),
):
    """Remove um feriado pelo formato YYYY-MM-DD e notifica a TV."""
    feriado = db.get(Feriado, data_feriado)
    if not feriado:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Feriado não encontrado nesta data.",
        )

    db.delete(feriado)
    db.commit()

    gerenciador_sse.publicar("feriados_atualizados", {"data": data_feriado.isoformat()})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
