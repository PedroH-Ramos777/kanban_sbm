"""
================================================================================
storage_provider.py — Abstração de Armazenamento (Local vs Supabase Storage)
================================================================================
Responsabilidade:
    Unificar o salvamento, leitura e remoção de PDFs e logomarcas:
      - Modo Local (Docker On-Premise): grava e lê em `./storage/pdfs` e `./storage/logos`.
      - Modo Nuvem (Supabase): envia para os buckets privados `desenhos-op` e
        `logos-nomenclatura` usando `SUPABASE_URL` e `SUPABASE_SERVICE_KEY`,
        gerando URLs assinadas temporárias de 60 minutos (3600s).
================================================================================
"""

from pathlib import Path
from functools import lru_cache

from fastapi import HTTPException, status

from app.config import settings


@lru_cache(maxsize=4)
def _obter_cliente_supabase(url: str, key: str):
    """Inicializa cliente Supabase sob demanda mantendo cache por credencial."""
    from supabase import create_client

    return create_client(url, key)


def obter_supabase():
    """Retorna o cliente oficial do Supabase configurado no ambiente."""
    return _obter_cliente_supabase(
        settings.SUPABASE_URL.strip(),
        settings.SUPABASE_SERVICE_KEY.strip(),
    )


def salvar_arquivo(
    bucket: str,
    nome_arquivo: str,
    conteudo: bytes,
    content_type: str,
    pasta_local: Path,
) -> None:
    """Salva o arquivo no Supabase Storage (se ativo) ou no disco local."""
    if settings.usar_supabase_storage:
        cliente = obter_supabase()
        cliente.storage.from_(bucket).upload(
            path=nome_arquivo,
            file=conteudo,
            file_options={"content-type": content_type, "upsert": "true"},
        )
        return

    pasta_base = pasta_local.resolve()
    destino = (pasta_base / nome_arquivo).resolve()
    if pasta_base not in destino.parents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Caminho de arquivo inválido.",
        )
    destino.write_bytes(conteudo)


def gerar_url_assinada(
    bucket: str,
    nome_arquivo: str,
    expiracao_segundos: int = 3600,
) -> str:
    """Gera URL assinada temporária (padrão 60 minutos) no Supabase Storage."""
    cliente = obter_supabase()
    resposta = cliente.storage.from_(bucket).create_signed_url(
        path=nome_arquivo,
        expires_in=expiracao_segundos,
    )
    url_assinada = (
        resposta.get("signedURL")
        or resposta.get("signedUrl")
        or resposta.get("signed_url")
    )
    if not url_assinada:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Não foi possível gerar URL assinada no Supabase Storage.",
        )
    return url_assinada


def remover_arquivo(bucket: str, nome_arquivo: str, pasta_local: Path) -> None:
    """Remove o arquivo do Supabase Storage (se ativo) ou do disco local."""
    if settings.usar_supabase_storage:
        try:
            cliente = obter_supabase()
            cliente.storage.from_(bucket).remove([nome_arquivo])
        except Exception:
            pass
        return

    pasta_base = pasta_local.resolve()
    destino = (pasta_base / nome_arquivo).resolve()
    try:
        if pasta_base in destino.parents and destino.is_file():
            destino.unlink()
    except OSError:
        pass
