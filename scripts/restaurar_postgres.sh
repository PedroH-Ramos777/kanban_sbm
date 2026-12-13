#!/usr/bin/env bash
# ==============================================================================
# scripts/restaurar_postgres.sh — Restauração de Dump PostgreSQL (RTO < 1h)
# ==============================================================================
# Uso:
#   ./scripts/restaurar_postgres.sh backups/sbm_kanban_20261213_020000.sql.gz
#
# Atenção:
#   Este script substitui os dados do banco atual pelo conteúdo do backup.
#   Em testes de auditoria, prefira testar primeiro em um banco temporário.
# ==============================================================================

set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Uso: $0 <caminho_arquivo_backup.sql.gz>"
  exit 1
fi

ARQUIVO_BACKUP="$1"
if [[ ! -f "${ARQUIVO_BACKUP}" ]]; then
  echo "[ERRO] Arquivo não encontrado: ${ARQUIVO_BACKUP}"
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

set -a
# shellcheck disable=SC1091
source .env
set +a

echo "Você está prestes a restaurar '${ARQUIVO_BACKUP}' no banco '${POSTGRES_DB}'."
read -r -p "Digite RESTAURAR para confirmar: " CONFIRMACAO
if [[ "${CONFIRMACAO}" != "RESTAURAR" ]]; then
  echo "Operação cancelada."
  exit 0
fi

echo "[1/3] Parando backend temporariamente para evitar conexões ativas..."
docker compose -f docker-compose.prod.yml stop backend || docker compose stop backend

echo "[2/3] Limpando schema público e restaurando backup..."
docker exec -e PGPASSWORD="${POSTGRES_PASSWORD}" sbm_kanban_db \
  psql -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"

gunzip -c "${ARQUIVO_BACKUP}" | docker exec -i -e PGPASSWORD="${POSTGRES_PASSWORD}" sbm_kanban_db \
  psql -U "${POSTGRES_USER}" -d "${POSTGRES_DB}"

echo "[3/3] Subindo backend novamente (aplicando Alembic se necessário)..."
docker compose -f docker-compose.prod.yml up -d backend || docker compose up -d backend

echo "[CONCLUÍDO] Banco restaurado com sucesso a partir de ${ARQUIVO_BACKUP}."
