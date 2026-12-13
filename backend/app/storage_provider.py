"""
================================================================================
storage_provider.py — Abstração de Armazenamento (Local, Supabase e AWS S3)
================================================================================
Responsabilidade:
    Unificar o salvamento, leitura e remoção de PDFs e logomarcas:
      - Modo Local (Docker On-Premise): grava e lê em `./storage/pdfs` e `./storage/logos`.
      - Modo Supabase (Etapa 4): envia para buckets privados `desenhos-op` e
        `logos-nomenclatura` gerando URLs assinadas temporárias de 60 minutos.
      - Modo AWS S3 / Lightsail Object Storage (Etapa 6A): envia para o bucket
        privado `AWS_BUCKET_NAME` usando prefixos `pdfs/` e `logos/` e gera URLs
        pré-assinadas S3v4 de 60 minutos (3600s).
================================================================================
"""

from functools import lru_cache
from pathlib import Path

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


@lru_cache(maxsize=4)
def _obter_cliente_s3(
    region: str,
    access_key: str,
    secret_key: str,
    endpoint_url: str,
):
    """Inicializa cliente boto3 S3 sob demanda (compatível com AWS S3 e Lightsail Bucket)."""
    import boto3
    from botocore.config import Config

    kwargs: dict = {
        "region_name": region,
        "config": Config(signature_version="s3v4"),
    }
    if endpoint_url:
        kwargs["endpoint_url"] = endpoint_url
    if access_key and secret_key:
        kwargs["aws_access_key_id"] = access_key
        kwargs["aws_secret_access_key"] = secret_key
    return boto3.client("s3", **kwargs)


def obter_s3():
    """Retorna o cliente boto3 S3 configurado para o ambiente atual."""
    return _obter_cliente_s3(
        settings.AWS_REGION.strip() or "sa-east-1",
        settings.AWS_ACCESS_KEY_ID.strip(),
        settings.AWS_SECRET_ACCESS_KEY.strip(),
        settings.S3_ENDPOINT_URL.strip(),
    )


def _resolver_prefixo_s3(bucket: str, prefixo_s3: str = "") -> str:
    """Define o prefixo dentro do bucket único (`pdfs/` ou `logos/`)."""
    limpo = prefixo_s3.strip("/")
    if limpo:
        return limpo
    if bucket == settings.SUPABASE_BUCKET_LOGOS:
        return "logos"
    return "pdfs"


def chave_objeto_s3(nome_arquivo: str, bucket: str = "", prefixo_s3: str = "") -> str:
    """Monta a chave completa do objeto no S3/Lightsail (ex.: `pdfs/op1_abc.pdf`)."""
    prefixo = _resolver_prefixo_s3(bucket, prefixo_s3)
    return f"{prefixo}/{nome_arquivo}" if prefixo else nome_arquivo


def salvar_arquivo(
    bucket: str,
    nome_arquivo: str,
    conteudo: bytes,
    content_type: str,
    pasta_local: Path,
    prefixo_s3: str = "",
) -> None:
    """Salva o arquivo no AWS S3/Lightsail, Supabase Storage ou disco local."""
    if settings.usar_s3_storage:
        cliente_s3 = obter_s3()
        cliente_s3.put_object(
            Bucket=settings.AWS_BUCKET_NAME.strip(),
            Key=chave_objeto_s3(nome_arquivo, bucket=bucket, prefixo_s3=prefixo_s3),
            Body=conteudo,
            ContentType=content_type,
        )
        return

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
    prefixo_s3: str = "",
) -> str:
    """Gera URL assinada temporária (padrão 60 minutos) no S3/Lightsail ou Supabase."""
    if settings.usar_s3_storage:
        cliente_s3 = obter_s3()
        url_s3 = cliente_s3.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": settings.AWS_BUCKET_NAME.strip(),
                "Key": chave_objeto_s3(nome_arquivo, bucket=bucket, prefixo_s3=prefixo_s3),
            },
            ExpiresIn=expiracao_segundos,
        )
        if not url_s3:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Não foi possível gerar URL assinada no bucket S3/Lightsail.",
            )
        return url_s3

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


def remover_arquivo(
    bucket: str,
    nome_arquivo: str,
    pasta_local: Path,
    prefixo_s3: str = "",
) -> None:
    """Remove o arquivo do AWS S3/Lightsail, Supabase Storage ou disco local."""
    if settings.usar_s3_storage:
        try:
            cliente_s3 = obter_s3()
            cliente_s3.delete_object(
                Bucket=settings.AWS_BUCKET_NAME.strip(),
                Key=chave_objeto_s3(nome_arquivo, bucket=bucket, prefixo_s3=prefixo_s3),
            )
        except Exception:
            pass
        return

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
