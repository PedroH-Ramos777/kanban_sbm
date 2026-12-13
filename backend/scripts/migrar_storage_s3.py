"""
================================================================================
scripts/migrar_storage_s3.py — Migração Idempotente de ./storage para AWS S3
================================================================================
Responsabilidade:
    Enviar PDFs (`./storage/pdfs/*.pdf`) e logomarcas (`./storage/logos/*.webp`)
    existentes no disco local para o bucket privado S3 / Lightsail Object Storage
    nos prefixos `pdfs/` e `logos/`, sem sobrescrever objetos já migrados.

Uso (dentro de `backend/`):
    python -m scripts.migrar_storage_s3
================================================================================
"""

from pathlib import Path
import sys

from botocore.exceptions import ClientError

# Permite executar diretamente `python backend/scripts/migrar_storage_s3.py`
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings  # noqa: E402
from app.storage_provider import chave_objeto_s3, obter_s3  # noqa: E402


def _objeto_existe(cliente_s3, bucket: str, chave: str) -> bool:
    try:
        cliente_s3.head_object(Bucket=bucket, Key=chave)
        return True
    except ClientError as exc:
        codigo = exc.response.get("Error", {}).get("Code", "")
        if codigo in {"404", "NoSuchKey", "NotFound"}:
            return False
        raise


def migrar_pasta(
    cliente_s3,
    bucket: str,
    pasta_local: Path,
    padrao: str,
    prefixo_s3: str,
    content_type: str,
) -> tuple[int, int]:
    """Envia arquivos de uma pasta local para o S3 pulando os que já existem."""
    enviados = 0
    pulados = 0

    for arquivo in sorted(pasta_local.glob(padrao)):
        if not arquivo.is_file():
            continue
        chave = chave_objeto_s3(arquivo.name, prefixo_s3=prefixo_s3)
        if _objeto_existe(cliente_s3, bucket, chave):
            pulados += 1
            continue

        cliente_s3.put_object(
            Bucket=bucket,
            Key=chave,
            Body=arquivo.read_bytes(),
            ContentType=content_type,
        )
        enviados += 1

    return enviados, pulados


def main() -> int:
    bucket = settings.AWS_BUCKET_NAME.strip()
    if not bucket:
        print("Erro: defina AWS_BUCKET_NAME no .env antes de executar a migração.")
        return 1

    cliente_s3 = obter_s3()
    pdfs_env, pdfs_pul = migrar_pasta(
        cliente_s3,
        bucket,
        settings.pdf_storage_path,
        "*.pdf",
        "pdfs",
        "application/pdf",
    )
    logos_env, logos_pul = migrar_pasta(
        cliente_s3,
        bucket,
        settings.logo_storage_path,
        "*.webp",
        "logos",
        "image/webp",
    )

    print(
        f"Migração S3 concluída (bucket={bucket}): "
        f"PDFs enviados={pdfs_env}, pulados={pdfs_pul} | "
        f"Logos enviadas={logos_env}, puladas={logos_pul}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
