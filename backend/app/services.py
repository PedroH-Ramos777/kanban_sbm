"""
================================================================================
services.py — Regras de Negócio da SBM Fundição
================================================================================
Responsabilidade:
    Centralizar todos os cálculos de produção e prazos do sistema:
      1. Avanço percentual (25% por setor concluído, 12,5% em andamento).
      2. Status macro automático (`a_iniciar`, `em_producao`, `concluida`).
      3. Cálculo de dias úteis desconsiderando fins de semana e feriados.
      4. Semáforo de urgência (Verde, Amarelo, Laranja e Vermelho).

Onde alterar regras de negócio:
    - Pesos por status de setor -> dicionário `PESOS_ETAPA`.
    - Limiar de dias úteis para "Em Atenção" -> variável `DIAS_UTEIS_ATENCAO` no `.env`.
    - Ordem dos setores -> `ORDEM_SETORES` em `models.py`.
================================================================================
"""

from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from typing import Iterable
from uuid import uuid4

from fastapi import HTTPException, status
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    ORDEM_SETORES,
    EtapaOP,
    HistoricoOP,
    OrdemProducao,
    StatusEtapa,
    StatusMacro,
)
from app.schemas import (
    AnexoOPResponse,
    EtapaOPResponse,
    ItemOPResponse,
    OPResponse,
    PainelTVResponse,
    ResumoPainelTV,
    SemaforoResponse,
)

# ------------------------------------------------------------------------------
# Pesos de avanço percentual por status de cada setor (4 setores x 25% = 100%)
# Altere aqui caso mude a quantidade de setores ou o peso de "em_andamento".
# ------------------------------------------------------------------------------
PESOS_ETAPA: dict[str, float] = {
    StatusEtapa.CONCLUIDO.value: 25.0,
    StatusEtapa.EM_ANDAMENTO.value: 12.5,
    StatusEtapa.PENDENTE.value: 0.0,
}


def hoje_local() -> date:
    """Retorna a data atual no fuso horário da fábrica (America/Fortaleza)."""
    return datetime.now(settings.timezone).date()


def agora_local() -> datetime:
    """Retorna data/hora atual no fuso horário da fábrica (America/Fortaleza)."""
    return datetime.now(settings.timezone)


def calcular_avanco_percentual(etapas: Iterable[EtapaOP]) -> float:
    """
    Soma o percentual de cada uma das 4 etapas da OP.
    Retorna um valor entre 0.0 e 100.0 (arredondado para 1 casa decimal).
    """
    total = sum(PESOS_ETAPA.get(etapa.status, 0.0) for etapa in etapas)
    return round(min(total, 100.0), 1)


def determinar_status_macro(
    etapas: Iterable[EtapaOP],
    data_conclusao_atual: date | None = None,
    data_referencia: date | None = None,
) -> tuple[StatusMacro, date | None]:
    """
    Define o status macro da OP automaticamente com base nas 4 etapas:
      - Todas concluídas -> `concluida` (registra `data_conclusao` se ainda não tiver)
      - Todas pendentes  -> `a_iniciar` (`data_conclusao` volta para None)
      - Qualquer outro caso -> `em_producao` (`data_conclusao` volta para None)
    """
    lista_etapas = list(etapas)
    if not lista_etapas:
        return StatusMacro.A_INICIAR, None

    statuses = {etapa.status for etapa in lista_etapas}

    if statuses == {StatusEtapa.CONCLUIDO.value}:
        data_fim = data_conclusao_atual or data_referencia or hoje_local()
        return StatusMacro.CONCLUIDA, data_fim

    if statuses == {StatusEtapa.PENDENTE.value}:
        return StatusMacro.A_INICIAR, None

    return StatusMacro.EM_PRODUCAO, None


def _eh_dia_util(dia: date, feriados: set[date]) -> bool:
    """Retorna True se o dia não for sábado (5), domingo (6) nem feriado."""
    return dia.weekday() < 5 and dia not in feriados


def calcular_dias_uteis(
    data_origem: date,
    data_entrega: date,
    feriados: set[date] | None = None,
) -> int:
    """
    Calcula a quantidade de dias úteis entre `data_origem` (hoje) e `data_entrega`.

    Regras:
      - `data_entrega == data_origem`: retorna 0 ("Entrega hoje").
      - `data_entrega > data_origem`: conta os dias úteis no intervalo
        (data_origem, data_entrega]. Retorna >= 0.
      - `data_entrega < data_origem`: conta os dias úteis no intervalo
        (data_entrega, data_origem] e retorna negativo. Caso só tenham passado
        dias não úteis entre a data vencida e hoje (ex.: entrega sexta, consulta
        sábado), retorna -1 para garantir que apareça como atrasada.
    """
    conjunto_feriados = feriados or set()

    if data_entrega == data_origem:
        return 0

    if data_entrega > data_origem:
        dias = 0
        cursor = data_origem + timedelta(days=1)
        while cursor <= data_entrega:
            if _eh_dia_util(cursor, conjunto_feriados):
                dias += 1
            cursor += timedelta(days=1)
        return dias

    # Caso atrasado (data_entrega < data_origem)
    dias_atraso = 0
    cursor = data_entrega + timedelta(days=1)
    while cursor <= data_origem:
        if _eh_dia_util(cursor, conjunto_feriados):
            dias_atraso += 1
        cursor += timedelta(days=1)
    return -max(1, dias_atraso)


def classificar_semaforo(
    dias_uteis: int,
    limiar_atencao: int | None = None,
) -> SemaforoResponse:
    """
    Traduz o saldo de dias úteis no semáforo visual da SBM Fundição:
      - > limiar (padrão 3): Verde  — "X dias úteis restantes"
      - 1 a limiar:          Amarelo — "X dias úteis restantes"
      - 0:                   Laranja — "Entrega hoje"
      - < 0:                 Vermelho — "X dias úteis em atraso"
    """
    limiar = settings.DIAS_UTEIS_ATENCAO if limiar_atencao is None else limiar_atencao

    if dias_uteis > limiar:
        texto = (
            "1 dia útil restante"
            if dias_uteis == 1
            else f"{dias_uteis} dias úteis restantes"
        )
        return SemaforoResponse(
            nivel="em_dia",
            cor="verde",
            texto=texto,
            dias_uteis=dias_uteis,
        )

    if 1 <= dias_uteis <= limiar:
        texto = (
            "1 dia útil restante"
            if dias_uteis == 1
            else f"{dias_uteis} dias úteis restantes"
        )
        return SemaforoResponse(
            nivel="atencao",
            cor="amarelo",
            texto=texto,
            dias_uteis=dias_uteis,
        )

    if dias_uteis == 0:
        return SemaforoResponse(
            nivel="hoje",
            cor="laranja",
            texto="Entrega hoje",
            dias_uteis=0,
        )

    atraso = abs(dias_uteis)
    texto = (
        "1 dia útil em atraso"
        if atraso == 1
        else f"{atraso} dias úteis em atraso"
    )
    return SemaforoResponse(
        nivel="atrasado",
        cor="vermelho",
        texto=texto,
        dias_uteis=dias_uteis,
    )


def ordenar_etapas(etapas: Iterable[EtapaOP]) -> list[EtapaOP]:
    """Garante que as etapas sempre sejam retornadas na ordem fixa da fábrica."""
    indice_setor = {setor.value: pos for pos, setor in enumerate(ORDEM_SETORES)}
    return sorted(etapas, key=lambda etapa: indice_setor.get(etapa.setor, 999))


def montar_op_response(
    op: OrdemProducao,
    feriados: set[date],
    data_referencia: date | None = None,
) -> OPResponse:
    """Converte o modelo ORM `OrdemProducao` em `OPResponse` com todos os cálculos."""
    hoje = data_referencia or hoje_local()
    etapas_ordenadas = ordenar_etapas(op.etapas)
    avanco = calcular_avanco_percentual(etapas_ordenadas)
    dias_uteis = calcular_dias_uteis(hoje, op.data_entrega, feriados)
    semaforo = classificar_semaforo(dias_uteis)
    total_anexos = len(op.anexos)

    return OPResponse(
        id=op.id,
        codigo_op=op.codigo_op,
        cliente=op.cliente,
        data_pedido=op.data_pedido,
        data_entrega=op.data_entrega,
        data_conclusao=op.data_conclusao,
        observacoes=op.observacoes,
        status_macro=StatusMacro(op.status_macro),
        criado_em=op.criado_em,
        atualizado_em=op.atualizado_em,
        avanco_percentual=avanco,
        dias_uteis_restantes=dias_uteis,
        semaforo=semaforo,
        possui_anexo=total_anexos > 0,
        total_anexos=total_anexos,
        possui_logo=bool(op.logo_nomenclatura_path),
        logo_url=(
            f"/api/ops/{op.id}/logo?v={Path(op.logo_nomenclatura_path).stem}"
            if op.logo_nomenclatura_path
            else None
        ),
        itens=[ItemOPResponse.model_validate(item) for item in op.itens],
        etapas=[EtapaOPResponse.model_validate(etapa) for etapa in etapas_ordenadas],
        anexos=[AnexoOPResponse.model_validate(anexo) for anexo in op.anexos],
    )


def registrar_historico(
    db: Session,
    op_id: int,
    usuario_id: int | None,
    acao: str,
    detalhes: str,
) -> None:
    """Grava uma entrada na trilha de auditoria `historico_op` (sempre em UTC)."""
    db.add(
        HistoricoOP(
            op_id=op_id,
            usuario_id=usuario_id,
            acao=acao,
            detalhes=detalhes,
            criado_em=datetime.now(timezone.utc),
        )
    )


FORMATOS_IMAGEM_PERMITIDOS = {"PNG", "JPEG", "WEBP"}


def otimizar_logo_bytes(conteudo: bytes) -> bytes:
    """
    Valida a assinatura real da imagem com Pillow (PNG/JPEG/WEBP), remove
    metadados EXIF, redimensiona proporcionalmente para no máximo 400x400 px
    e devolve os bytes no formato WEBP otimizado.
    """
    if len(conteudo) > settings.max_logo_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"A logomarca excede o limite máximo de {settings.MAX_LOGO_SIZE_MB} MB.",
        )

    try:
        with Image.open(BytesIO(conteudo)) as probe:
            formato = (probe.format or "").upper()
            probe.verify()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Arquivo de imagem inválido. Envie PNG, JPG ou WEBP.",
        ) from exc

    if formato not in FORMATOS_IMAGEM_PERMITIDOS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato não suportado. Utilize PNG, JPG/JPEG ou WEBP.",
        )

    with Image.open(BytesIO(conteudo)) as img:
        img = ImageOps.exif_transpose(img)
        modo = "RGBA" if img.mode in ("RGBA", "LA", "P") else "RGB"
        img_limpa = img.convert(modo)
        img_limpa.thumbnail(
            (settings.LOGO_MAX_DIM, settings.LOGO_MAX_DIM),
            Image.Resampling.LANCZOS,
        )

        saida = BytesIO()
        img_limpa.save(saida, format="WEBP", quality=85, method=6)
        return saida.getvalue()


def otimizar_e_salvar_logo(op_id: int, conteudo: bytes) -> str:
    """Otimiza a imagem e salva no disco local (atalho legado para testes)."""
    webp_bytes = otimizar_logo_bytes(conteudo)
    nome_arquivo = f"logo_op{op_id}_{uuid4().hex}.webp"
    destino = settings.logo_storage_path / nome_arquivo
    destino.write_bytes(webp_bytes)
    return nome_arquivo


def montar_painel_tv(
    ops_ativas: Iterable[OrdemProducao],
    feriados: set[date],
    data_referencia: date | None = None,
) -> PainelTVResponse:
    """
    Constrói o payload completo do endpoint `/api/painel/tv`:
      - Ordena por urgência (`data_entrega ASC`, e desempate por `id ASC`).
      - Calcula os contadores do cabeçalho (atrasadas, entrega hoje, atenção, em dia).
    """
    hoje = data_referencia or hoje_local()
    ops_ordenadas = sorted(ops_ativas, key=lambda op: (op.data_entrega, op.id))
    respostas = [montar_op_response(op, feriados, data_referencia=hoje) for op in ops_ordenadas]

    contadores = {
        "atrasado": 0,
        "hoje": 0,
        "atencao": 0,
        "em_dia": 0,
    }
    for op_resp in respostas:
        contadores[op_resp.semaforo.nivel] += 1

    resumo = ResumoPainelTV(
        total_ativas=len(respostas),
        atrasadas=contadores["atrasado"],
        entrega_hoje=contadores["hoje"],
        em_atencao=contadores["atencao"],
        em_dia=contadores["em_dia"],
    )

    return PainelTVResponse(
        atualizado_em=agora_local(),
        resumo=resumo,
        ordens=respostas,
    )
