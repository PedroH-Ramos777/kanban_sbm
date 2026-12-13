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

from datetime import date, datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app import storage_provider
from app.auth import exigir_admin, obter_usuario_atual
from app.config import settings
from app.database import get_db
from app.models import (
    ORDEM_SETORES,
    EtapaOP,
    Feriado,
    HistoricoOP,
    ItemOP,
    OrdemProducao,
    SetorProducao,
    StatusEtapa,
    StatusMacro,
    Usuario,
)
from app.realtime import gerenciador_sse
from app.schemas import EtapaOPUpdate, HistoricoOPResponse, OPCreate, OPResponse, OPUpdate
from app.services import (
    agora_local,
    determinar_status_macro,
    montar_op_response,
    otimizar_logo_bytes,
    registrar_historico,
)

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
    usuario: Usuario = Depends(obter_usuario_atual),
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
        criado_por_id=usuario.id,
        atualizado_por_id=usuario.id,
        atualizado_em=datetime.now(timezone.utc),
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
    db.flush()
    registrar_historico(
        db,
        op_id=nova_op.id,
        usuario_id=usuario.id,
        acao="CRIAR_OP",
        detalhes=f"OP {codigo} criada para {payload.cliente} (entrega {payload.data_entrega.strftime('%d/%m/%Y')}).",
    )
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
    usuario: Usuario = Depends(obter_usuario_atual),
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

    alteracoes: list[str] = []
    if op.cliente != payload.cliente:
        alteracoes.append(f"Cliente: {op.cliente} -> {payload.cliente}")
    if op.data_entrega != payload.data_entrega:
        alteracoes.append(
            f"Entrega: {op.data_entrega.strftime('%d/%m/%Y')} -> {payload.data_entrega.strftime('%d/%m/%Y')}"
        )
    if (op.observacoes or "") != (payload.observacoes or ""):
        alteracoes.append("Observações atualizadas")
    if len(op.itens) != len(payload.itens):
        alteracoes.append(f"Itens: {len(op.itens)} -> {len(payload.itens)}")

    op.codigo_op = codigo_normalizado
    op.cliente = payload.cliente
    op.data_pedido = payload.data_pedido
    op.data_entrega = payload.data_entrega
    op.observacoes = payload.observacoes
    op.atualizado_por_id = usuario.id
    op.atualizado_em = datetime.now(timezone.utc)

    # Substitui a lista de itens mantendo integridade simples na edição do modal
    op.itens.clear()
    for item in payload.itens:
        op.itens.append(ItemOP(produto=item.produto, quantidade=item.quantidade))

    registrar_historico(
        db,
        op_id=op.id,
        usuario_id=usuario.id,
        acao="EDITAR_OP",
        detalhes="; ".join(alteracoes) if alteracoes else "Dados da OP atualizados.",
    )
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
    usuario: Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """
    Atualiza o status de um setor específico (`modelagem`, `fusao`, `acabamento`, `pintura`).
    Recalcula automaticamente `status_macro` e `data_conclusao` (quando atingir 100%).
    """
    op = carregar_op_completa(db, op_id)

    etapa_alvo = next((e for e in op.etapas if e.setor == setor.value), None)
    status_anterior = etapa_alvo.status if etapa_alvo else StatusEtapa.PENDENTE.value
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
    op.atualizado_por_id = usuario.id
    op.atualizado_em = datetime.now(timezone.utc)

    registrar_historico(
        db,
        op_id=op.id,
        usuario_id=usuario.id,
        acao="AVANCAR_ETAPA",
        detalhes=f"Setor {setor.value}: {status_anterior} -> {payload.status.value}.",
    )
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
    """Remove a OP, seus registros vinculados, PDFs e logomarca física no disco."""
    op = carregar_op_completa(db, op_id)

    anexos_para_apagar = [anexo.caminho_arquivo for anexo in op.anexos]
    logo_para_apagar = op.logo_nomenclatura_path

    db.delete(op)
    db.commit()

    for nome_pdf in anexos_para_apagar:
        storage_provider.remover_arquivo(
            bucket=settings.SUPABASE_BUCKET_PDFS,
            nome_arquivo=nome_pdf,
            pasta_local=settings.pdf_storage_path,
        )
    if logo_para_apagar:
        storage_provider.remover_arquivo(
            bucket=settings.SUPABASE_BUCKET_LOGOS,
            nome_arquivo=logo_para_apagar,
            pasta_local=settings.logo_storage_path,
        )

    gerenciador_sse.publicar("op_removida", {"op_id": op_id})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{op_id}/historico", response_model=list[HistoricoOPResponse])
def listar_historico_op(
    op_id: int,
    _usuario: Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Retorna a trilha de auditoria da OP em ordem cronológica decrescente."""
    carregar_op_completa(db, op_id)
    registros = (
        db.query(HistoricoOP)
        .options(joinedload(HistoricoOP.usuario))
        .filter(HistoricoOP.op_id == op_id)
        .order_by(HistoricoOP.criado_em.desc(), HistoricoOP.id.desc())
        .all()
    )
    return [
        HistoricoOPResponse(
            id=r.id,
            op_id=r.op_id,
            usuario_id=r.usuario_id,
            usuario_nome=r.usuario.nome if r.usuario else "Sistema",
            acao=r.acao,
            detalhes=r.detalhes,
            criado_em=r.criado_em,
        )
        for r in registros
    ]


@router.post("/{op_id}/logo", response_model=OPResponse)
async def enviar_logo_op(
    op_id: int,
    arquivo: UploadFile = File(...),
    usuario: Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Recebe, valida, otimiza via Pillow (<= 400x400 WEBP) e salva no Storage."""
    op = carregar_op_completa(db, op_id)
    conteudo = await arquivo.read(settings.max_logo_size_bytes + 1)
    webp_bytes = otimizar_logo_bytes(conteudo)
    nome_novo = f"logo_op{op_id}_{uuid4().hex}.webp"
    storage_provider.salvar_arquivo(
        bucket=settings.SUPABASE_BUCKET_LOGOS,
        nome_arquivo=nome_novo,
        conteudo=webp_bytes,
        content_type="image/webp",
        pasta_local=settings.logo_storage_path,
    )

    nome_antigo = op.logo_nomenclatura_path
    op.logo_nomenclatura_path = nome_novo
    op.atualizado_por_id = usuario.id
    op.atualizado_em = datetime.now(timezone.utc)
    registrar_historico(
        db,
        op_id=op.id,
        usuario_id=usuario.id,
        acao="ANEXAR_LOGOMARCA",
        detalhes=f"Logomarca do cliente atualizada ({arquivo.filename or 'imagem'}).",
    )
    db.commit()

    if nome_antigo:
        storage_provider.remover_arquivo(
            bucket=settings.SUPABASE_BUCKET_LOGOS,
            nome_arquivo=nome_antigo,
            pasta_local=settings.logo_storage_path,
        )

    op_atualizada = carregar_op_completa(db, op_id)
    gerenciador_sse.publicar("logo_atualizada", {"op_id": op_id})
    feriados = carregar_feriados(db)
    return montar_op_response(op_atualizada, feriados)


@router.get("/{op_id}/logo")
def obter_logo_op(op_id: int, db: Session = Depends(get_db)):
    """Serve a logomarca otimizada do disco local ou redireciona via URL assinada em nuvem."""
    op = db.get(OrdemProducao, op_id)
    if not op or not op.logo_nomenclatura_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Logomarca não encontrada.")

    if settings.usar_storage_nuvem:
        url_assinada = storage_provider.gerar_url_assinada(
            bucket=settings.SUPABASE_BUCKET_LOGOS,
            nome_arquivo=op.logo_nomenclatura_path,
            expiracao_segundos=3600,
            prefixo_s3="logos",
        )
        return RedirectResponse(url=url_assinada, status_code=status.HTTP_307_TEMPORARY_REDIRECT)

    pasta_base = settings.logo_storage_path.resolve()
    caminho = (pasta_base / op.logo_nomenclatura_path).resolve()
    if pasta_base not in caminho.parents or not caminho.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Arquivo de logomarca ausente.")

    return FileResponse(
        path=caminho,
        media_type="image/webp",
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "public, max-age=300",
        },
    )


@router.delete("/{op_id}/logo", response_model=OPResponse)
def remover_logo_op(
    op_id: int,
    usuario: Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Remove a logomarca vinculada à OP e registra na auditoria."""
    op = carregar_op_completa(db, op_id)
    nome_antigo = op.logo_nomenclatura_path
    if nome_antigo:
        op.logo_nomenclatura_path = None
        op.atualizado_por_id = usuario.id
        op.atualizado_em = datetime.now(timezone.utc)
        registrar_historico(
            db,
            op_id=op.id,
            usuario_id=usuario.id,
            acao="REMOVER_LOGOMARCA",
            detalhes="Logomarca do cliente removida.",
        )
        db.commit()

        storage_provider.remover_arquivo(
            bucket=settings.SUPABASE_BUCKET_LOGOS,
            nome_arquivo=nome_antigo,
            pasta_local=settings.logo_storage_path,
        )

        gerenciador_sse.publicar("logo_atualizada", {"op_id": op_id})

    op_atualizada = carregar_op_completa(db, op_id)
    feriados = carregar_feriados(db)
    return montar_op_response(op_atualizada, feriados)
