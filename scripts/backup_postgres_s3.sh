#!/usr/bin/env bash
# ==============================================================================
# scripts/backup_postgres_s3.sh — Backup Diário PostgreSQL -> S3 (Regra 3-2-1)
# ==============================================================================
# O que este script faz:
#   1. Executa `pg_dump` no container `sbm_kanban_db` e comprime com `gzip`.
#   2. Mantém uma cópia local rotativa (últimos 7 dias) em `./backups/`.
#   3. Envia a cópia para fora da instância (`backups/db/YYYY/MM/...`) no bucket
#      privado S3/Lightsail reutilizando o `boto3` já instalado em `sbm_kanban_api`
#      (com criptografia em repouso AES256).
#
# Agendamento recomendado no cron da instância Lightsail (todo dia às 02:00):
#   0 2 * * * cd /home/ubuntu/kanban_sbm && ./scripts/backup_postgres_s3.sh >> /var/log/sbm_backup.log 2>&1
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

if [[ ! -f .env ]]; then
  echo "[ERRO] Arquivo .env não encontrado em $PROJECT_DIR"
  exit 1
fi

set -a
# shellcheck disable=SC1091
source .env
set +a

BACKUP_DIR="${PROJECT_DIR}/backups"
mkdir -p "$BACKUP_DIR"

DATA_HORA="$(date +%Y%m%d_%H%M%S)"
ANO_MES="$(date +%Y/%m)"
ARQUIVO_SQL_GZ="${BACKUP_DIR}/sbm_kanban_${DATA_HORA}.sql.gz"
CHAVE_S3="backups/db/${ANO_MES}/sbm_kanban_${DATA_HORA}.sql.gz"

echo "[1/3] Gerando dump comprimido de ${POSTGRES_DB}..."
docker exec -e PGPASSWORD="${POSTGRES_PASSWORD}" sbm_kanban_db \
  pg_dump -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" --no-owner --no-acl \
  | gzip -9 > "${ARQUIVO_SQL_GZ}"

if [[ ! -s "${ARQUIVO_SQL_GZ}" ]]; then
  echo "[ERRO] O arquivo de backup ficou vazio."
  rm -f "${ARQUIVO_SQL_GZ}"
  exit 1
fi

if [[ -n "${AWS_BUCKET_NAME:-}" ]]; then
  echo "[2/3] Enviando cópia externa para bucket privado (${CHAVE_S3})..."
  docker cp "${ARQUIVO_SQL_GZ}" sbm_kanban_api:/tmp/backup_upload.sql.gz
  docker exec sbm_kanban_api python -c "
from app.config import settings
from app.storage_provider import obter_s3

with open('/tmp/backup_upload.sql.gz', 'rb') as f:
    obter_s3().put_object(
        Bucket=settings.AWS_BUCKET_NAME.strip(),
        Key='${CHAVE_S3}',
        Body=f.read(),
        ContentType='application/gzip',
        ServerSideEncryption='AES256',
    )
"
  docker exec sbm_kanban_api rm -f /tmp/backup_upload.sql.gz
  echo "[OK] Backup enviado para s3://${AWS_BUCKET_NAME}/${CHAVE_S3}"
else
  echo "[AVISO] AWS_BUCKET_NAME não definido; backup mantido apenas localmente em ${ARQUIVO_SQL_GZ}"
fi

echo "[3/3] Aplicando retenção local (removendo dumps locais com mais de 7 dias)..."
find "${BACKUP_DIR}" -maxdepth 1 -name "sbm_kanban_*.sql.gz" -mtime +7 -delete

echo "[CONCLUÍDO] $(date -Iseconds) — Backup finalizado: ${ARQUIVO_SQL_GZ}"
