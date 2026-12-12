"""
================================================================================
routers/ops.py — Endpoints de Ordens de Produção (OP) e Avanço de Setores
================================================================================
Responsabilidade:
    Disponibilizar o CRUD completo das OPs e a atualização rápida das 4 etapas
    (Modelagem, Fusão, Acabamento, Pintura), recalculando automaticamente
    `status_macro`, `data_conclusao` e notificando o Painel TV via SSE.

Rotas:
    - GET    /api/ops
    - POST   /api/ops
    - GET    /api/ops/{op_id}
    - PUT    /api/ops/{op_id}
    - PATCH  /api/ops/{op_id}/etapas/{setor}
    - DELETE /api/ops/{op_id}
================================================================================
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.auth import exigir_acesso_leitura_tv, exigir_admin, obter_usuario_atual
from app.config import settings
from app.database import get_db
from app.models import (
    ORDEM_SETORES,
    EtapaOP,
    Feriado,
    ItemOP,
    OrdemProducao,
    SetorProducao,
    StatusEtapa,
    StatusMacro,
)
from app.realtime import gerenciador_sse
from app.schemas import EtapaOPUpdate, OPCreate, OPResponse, OPUpdate
from app.services import agora_local, determinar_status_macro, montar_op_response

router = APIRouter(prefix="/api/ops", tags=["Ordens de Produção"])


def carregar_feriados(db: Session) -> set[date]:
    """Busca todas as datas de feriados cadastradas para cálculo de dias úteis."""
    return {row[0] for row in db.query(Feriado.data).all()}


def carregar_op_completa(db: Session, op_id: int) -> OrdemProducao:
    """Carrega uma OP com itens, etapas e anexos em uma única consulta, ou retorna 404."""
    op = (
        db.query(OrdemProducao)
        .options(
            joinedload(OrdemProducao.itens),
            joinedload(OrdemProducao.etapas),
            joinedload(OrdemProducao.anexos),
        )
        .filter(OrdemProducao.id == op_id)
        .first()
    )
    if not op:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ordem de Produção #{op_id} não encontrada.",
        )
    return op


def gerar_proximo_codigo_op(db: Session) -> str:
    """
    Gera o próximo código sequencial no formato `OP-0001` caso o operador
    não informe um código manual ao cadastrar a OP.
    """
    codigos = [row[0] for row in db.query(OrdemProducao.codigo_op).all()]
    maior_numero = 0
    for codigo in codigos:
        if codigo.upper().startswith("OP-"):
            sufixo = codigo[3:]
            if sufixo.isdigit():
                maior_numero = max(maior_numero, int(sufixo))

    proximo = max(maior_numero, len(codigos)) + 1
    candidato = f"OP-{proximo:04d}"
    while db.query(OrdemProducao.id).filter(OrdemProducao.codigo_op == candidato).first():
        proximo += 1
        candidato = f"OP-{proximo:04d}"
    return candidato


@router.get("", response_model=list[OPResponse])
def listar_ops(
    status_macro: StatusMacro | None = Query(
        default=None,
        description="Filtrar por status macro (a_iniciar, em_producao, concluida).",
    ),
    busca: str | None = Query(
        default=None,
        description="Busca parcial por código da OP, cliente ou produto.",
    ),
    _acesso: None = Depends(exigir_acesso_leitura_tv),
    db: Session = Depends(get_db),
):
    """Lista OPs ordenadas pela data de entrega mais urgente."""
    consulta = db.query(OrdemProducao).options(
        joinedload(OrdemProducao.itens),
        joinedload(OrdemProducao.etapas),
        joinedload(OrdemProducao.anexos),
    )

    if status_macro is not None:
        consulta = consulta.filter(OrdemProducao.status_macro == status_macro.value)

    if busca and busca.strip():
        termo = f"%{busca.strip()}%"
        consulta = consulta.filter(
            or_(
                OrdemProducao.codigo_op.ilike(termo),
                OrdemProducao.cliente.ilike(termo),
                OrdemProducao.itens.any(ItemOP.produto.ilike(termo)),
            )
        )

    ops = consulta.order_by(OrdemProducao.data_entrega.asc(), OrdemProducao.id.asc()).all()
    feriados = carregar_feriados(db)
    return [montar_op_response(op, feriados) for op in ops]


@router.post("", response_model=OPResponse, status_code=status.HTTP_201_CREATED)
def criar_op(
    payload: OPCreate,
    _admin=Depends(exigir_admin),
    db: Session = Depends(get_db),
):
    """Cadastra uma nova OP com seus itens e inicializa os 4 setores como `pendente`."""
    codigo = payload.codigo_op or gerar_proximo_codigo_op(db)

    existente = db.query(OrdemProducao.id).filter(OrdemProducao.codigo_op == codigo).first()
    if existente:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Já existe uma Ordem de Produção com o código '{codigo}'.",
        )

    nova_op = OrdemProducao(
        codigo_op=codigo,
        cliente=payload.cliente,
        data_pedido=payload.data_pedido,
        data_entrega=payload.data_entrega,
        observacoes=payload.observacoes,
        status_macro=StatusMacro.A_INICIAR.value,
    )

    for item in payload.itens:
        nova_op.itens.append(ItemOP(produto=item.produto, quantidade=item.quantidade))

    # Toda OP nasce obrigatoriamente com os 4 setores configurados como pendentes
    agora = agora_local()
    for setor in ORDEM_SETORES:
        nova_op.etapas.append(
            EtapaOP(
                setor=setor.value,
                status=StatusEtapa.PENDENTE.value,
                atualizado_em=agora,
            )
        )

    db.add(nova_op)
    db.commit()

    op_salva = carregar_op_completa(db, nova_op.id)
    gerenciador_sse.publicar("op_criada", {"op_id": op_salva.id, "codigo_op": op_salva.codigo_op})

    feriados = carregar_feriados(db)
    return montar_op_response(op_salva, feriados)


@router.get("/{op_id}", response_model=OPResponse)
def obter_op(
    op_id: int,
    _usuario=Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Retorna os detalhes completos de uma OP específica."""
    op = carregar_op_completa(db, op_id)
    feriados = carregar_feriados(db)
    return montar_op_response(op, feriados)


@router.put("/{op_id}", response_model=OPResponse)
def atualizar_op(
    op_id: int,
    payload: OPUpdate,
    _admin=Depends(exigir_admin),
    db: Session = Depends(get_db),
):
    """Atualiza os dados gerais e a lista de itens de uma OP existente."""
    op = carregar_op_completa(db, op_id)

    codigo_normalizado = payload.codigo_op.upper()
    duplicada = (
        db.query(OrdemProducao.id)
        .filter(
            OrdemProducao.codigo_op == codigo_normalizado,
            OrdemProducao.id != op_id,
        )
        .first()
    )
    if duplicada:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Já existe outra OP usando o código '{codigo_normalizado}'.",
        )

    op.codigo_op = codigo_normalizado
    op.cliente = payload.cliente
    op.data_pedido = payload.data_pedido
    op.data_entrega = payload.data_entrega
    op.observacoes = payload.observacoes

    # Substitui a lista de itens mantendo integridade simples na edição do modal
    op.itens.clear()
    for item in payload.itens:
        op.itens.append(ItemOP(produto=item.produto, quantidade=item.quantidade))

    db.commit()
    op_atualizada = carregar_op_completa(db, op_id)
    gerenciador_sse.publicar("op_atualizada", {"op_id": op_id})

    feriados = carregar_feriados(db)
    return montar_op_response(op_atualizada, feriados)


@router.patch("/{op_id}/etapas/{setor}", response_model=OPResponse)
def atualizar_etapa_op(
    op_id: int,
    setor: SetorProducao,
    payload: EtapaOPUpdate,
    _usuario=Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """
    Atualiza o status de um setor específico (`modelagem`, `fusao`, `acabamento`, `pintura`).
    Recalcula automaticamente `status_macro` e `data_conclusao` (quando atingir 100%).
    """
    op = carregar_op_completa(db, op_id)

    etapa_alvo = next((e for e in op.etapas if e.setor == setor.value), None)
    if etapa_alvo is None:
        etapa_alvo = EtapaOP(op_id=op.id, setor=setor.value, status=payload.status.value)
        op.etapas.append(etapa_alvo)
    else:
        etapa_alvo.status = payload.status.value
        etapa_alvo.atualizado_em = agora_local()

    novo_status_macro, nova_data_conclusao = determinar_status_macro(
        op.etapas,
        data_conclusao_atual=op.data_conclusao,
    )
    op.status_macro = novo_status_macro.value
    op.data_conclusao = nova_data_conclusao

    db.commit()
    op_atualizada = carregar_op_completa(db, op_id)
    gerenciador_sse.publicar(
        "etapa_atualizada",
        {
            "op_id": op_id,
            "setor": setor.value,
            "status": payload.status.value,
            "status_macro": op_atualizada.status_macro,
        },
    )

    feriados = carregar_feriados(db)
    return montar_op_response(op_atualizada, feriados)


@router.delete("/{op_id}", status_code=status.HTTP_204_NO_CONTENT)
def excluir_op(
    op_id: int,
    _admin=Depends(exigir_admin),
    db: Session = Depends(get_db),
):
    """Remove a OP, seus registros vinculados e os arquivos PDF físicos no disco."""
    op = carregar_op_completa(db, op_id)

    pasta_pdfs = settings.pdf_storage_path
    caminhos_para_apagar = [pasta_pdfs / anexo.caminho_arquivo for anexo in op.anexos]

    db.delete(op)
    db.commit()

    # Remove os PDFs físicos após confirmar a remoção no banco de dados
    for arquivo in caminhos_para_apagar:
        try:
            if arquivo.is_file():
                arquivo.unlink()
        except OSError:
            pass

    gerenciador_sse.publicar("op_removida", {"op_id": op_id})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
