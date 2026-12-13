"""
================================================================================
routers/anexos.py — Upload Seguro e Visualização Inline de Desenhos em PDF
================================================================================
Responsabilidade:
    Gerenciar os arquivos PDF anexados às Ordens de Produção:
      - POST   /api/ops/{op_id}/anexos     -> valida e salva o PDF no disco.
      - GET    /api/anexos/{anexo_id}/visualizar -> serve com `Content-Disposition: inline`.
      - DELETE /api/anexos/{anexo_id}      -> remove registro do banco e do disco.

Segurança e parâmetros ajustáveis:
    - O tamanho máximo é controlado por `MAX_PDF_SIZE_MB` no `.env` (padrão 25 MB).
    - Valida extensão `.pdf` e cabeçalho binário `%PDF` para evitar envio de
      arquivos inválidos renomeados.
================================================================================
"""

from datetime import datetime, timezone
from pathlib import Path
import re
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from sqlalchemy.orm import Session

from app import storage_provider
from app.auth import exigir_admin, obter_usuario_atual
from app.config import settings
from app.database import get_db
from app.models import AnexoOP, OrdemProducao, Usuario
from app.realtime import gerenciador_sse
from app.schemas import AnexoOPResponse
from app.services import registrar_historico

router = APIRouter(tags=["Anexos PDF"])

# Tamanho do bloco de leitura durante o upload (1 MB) para economizar memória
TAMANHO_BLOCO_LEITURA = 1024 * 1024


def _sanitizar_nome_cabecalho(nome_original: str) -> str:
    """Limpa aspas e caracteres especiais para usar no header Content-Disposition."""
    nome_base = Path(nome_original).name
    nome_limpo = re.sub(r'[^A-Za-z0-9._\- ()]', "_", nome_base)
    return nome_limpo or "desenho_tecnico.pdf"


def _resolver_caminho_seguro(caminho_arquivo: str) -> Path:
    """
    Garante que o arquivo acessado esteja estritamente dentro de `STORAGE_PDF_DIR`
    (proteção contra path traversal).
    """
    pasta_base = settings.pdf_storage_path.resolve()
    destino = (pasta_base / caminho_arquivo).resolve()
    if pasta_base not in destino.parents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Caminho de anexo inválido.",
        )
    return destino


@router.post(
    "/api/ops/{op_id}/anexos",
    response_model=AnexoOPResponse,
    status_code=status.HTTP_201_CREATED,
)
async def enviar_anexo_pdf(
    op_id: int,
    arquivo: UploadFile = File(...),
    usuario: Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """Recebe um desenho técnico em PDF, valida e vincula à OP."""
    op = db.get(OrdemProducao, op_id)
    if not op:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ordem de Produção #{op_id} não encontrada.",
        )

    nome_original = Path(arquivo.filename or "documento.pdf").name
    if not nome_original.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Apenas arquivos com extensão .pdf são permitidos.",
        )

    # Lê o arquivo em blocos respeitando o limite MAX_PDF_SIZE_MB do .env
    limite_bytes = settings.max_pdf_size_bytes
    partes: list[bytes] = []
    total_lido = 0

    while True:
        bloco = await arquivo.read(TAMANHO_BLOCO_LEITURA)
        if not bloco:
            break
        total_lido += len(bloco)
        if total_lido > limite_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"O arquivo excede o limite máximo de {settings.MAX_PDF_SIZE_MB} MB.",
            )
        partes.append(bloco)

    conteudo = b"".join(partes)
    if not conteudo.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Arquivo inválido: o conteúdo não corresponde a um PDF válido.",
        )

    nome_em_disco = f"op{op_id}_{uuid4().hex}.pdf"
    storage_provider.salvar_arquivo(
        bucket=settings.SUPABASE_BUCKET_PDFS,
        nome_arquivo=nome_em_disco,
        conteudo=conteudo,
        content_type="application/pdf",
        pasta_local=settings.pdf_storage_path,
    )

    anexo = AnexoOP(
        op_id=op_id,
        nome_original=nome_original[:255],
        caminho_arquivo=nome_em_disco,
    )
    db.add(anexo)
    op.atualizado_por_id = usuario.id
    op.atualizado_em = datetime.now(timezone.utc)
    registrar_historico(
        db,
        op_id=op_id,
        usuario_id=usuario.id,
        acao="ANEXAR_PDF",
        detalhes=f"PDF anexado: {nome_original[:255]}.",
    )
    db.commit()
    db.refresh(anexo)

    gerenciador_sse.publicar("anexo_adicionado", {"op_id": op_id, "anexo_id": anexo.id})
    return anexo


@router.get("/api/anexos/{anexo_id}/visualizar")
def visualizar_anexo_pdf(
    anexo_id: int,
    formato: str | None = Query(default=None, description="Use 'json' para obter apenas a URL assinada."),
    _usuario=Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    """
    Entrega o PDF com `Content-Disposition: inline` (disco local) ou gera URL
    assinada temporária de 60 minutos no Supabase Storage (nuvem).
    """
    anexo = db.get(AnexoOP, anexo_id)
    if not anexo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Anexo não encontrado.",
        )

    if settings.usar_storage_nuvem:
        url_assinada = storage_provider.gerar_url_assinada(
            bucket=settings.SUPABASE_BUCKET_PDFS,
            nome_arquivo=anexo.caminho_arquivo,
            expiracao_segundos=3600,
            prefixo_s3="pdfs",
        )
        if formato == "json":
            return JSONResponse({"url": url_assinada, "expira_em_segundos": 3600})
        return RedirectResponse(url=url_assinada, status_code=status.HTTP_307_TEMPORARY_REDIRECT)

    caminho_arquivo = _resolver_caminho_seguro(anexo.caminho_arquivo)
    if not caminho_arquivo.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Arquivo PDF não localizado no armazenamento local.",
        )

    nome_seguro = _sanitizar_nome_cabecalho(anexo.nome_original)
    return FileResponse(
        path=caminho_arquivo,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{nome_seguro}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete("/api/anexos/{anexo_id}", status_code=status.HTTP_204_NO_CONTENT)
def remover_anexo_pdf(
    anexo_id: int,
    admin: Usuario = Depends(exigir_admin),
    db: Session = Depends(get_db),
):
    """Remove o anexo do banco de dados e apaga o PDF correspondente do storage."""
    anexo = db.get(AnexoOP, anexo_id)
    if not anexo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Anexo não encontrado.",
        )

    op_id = anexo.op_id
    nome_anexo = anexo.nome_original
    caminho_relativo = anexo.caminho_arquivo

    db.delete(anexo)
    registrar_historico(
        db,
        op_id=op_id,
        usuario_id=admin.id,
        acao="REMOVER_PDF",
        detalhes=f"PDF removido: {nome_anexo}.",
    )
    db.commit()

    storage_provider.remover_arquivo(
        bucket=settings.SUPABASE_BUCKET_PDFS,
        nome_arquivo=caminho_relativo,
        pasta_local=settings.pdf_storage_path,
    )

    gerenciador_sse.publicar("anexo_removido", {"op_id": op_id, "anexo_id": anexo_id})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
