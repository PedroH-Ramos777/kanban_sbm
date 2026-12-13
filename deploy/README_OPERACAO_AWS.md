# Operação, Backups e Monitoramento AWS — SBM Fundição

Guia rápido de operação para manter o Kanban SBM seguro, recuperável e dentro do orçamento na **AWS Lightsail (`sa-east-1`)**.

## 1. Estratégia de Backup (Regra 3-2-1)
- **RPO alvo:** <= 24 horas (backup diário às 02:00).
- **RTO alvo:** <= 1 hora (restauração via Snapshot Lightsail ou `restaurar_postgres.sh`).
- **Camadas independentes:**
  1. **Dump diário local** (últimos 7 dias em `./backups/`).
  2. **Dump diário externo** no bucket privado S3/Lightsail (`backups/db/YYYY/MM/...`) criptografado em repouso (`AES256`), com regra de **Lifecycle** expirando backups após 30 dias.
  3. **Snapshots Automáticos do Lightsail** (disco completo da instância no console AWS, retenção de 7 dias).
  4. **Arquivos PDF e Logos** já armazenados diretamente no bucket privado S3/Lightsail (fora da instância).

### Agendar cron na instância Ubuntu
```bash
chmod +x scripts/backup_postgres_s3.sh scripts/restaurar_postgres.sh
(crontab -l 2>/dev/null; echo "0 2 * * * cd /home/ubuntu/kanban_sbm && ./scripts/backup_postgres_s3.sh >> /var/log/sbm_backup.log 2>&1") | crontab -
```

### Testar restauração em banco temporário (sem derrubar produção)
```bash
docker exec -e PGPASSWORD="$POSTGRES_PASSWORD" sbm_kanban_db createdb -U "$POSTGRES_USER" sbm_teste_restore
gunzip -c backups/sbm_kanban_YYYYMMDD_HHMMSS.sql.gz | docker exec -i -e PGPASSWORD="$POSTGRES_PASSWORD" sbm_kanban_db psql -U "$POSTGRES_USER" -d sbm_teste_restore
docker exec -e PGPASSWORD="$POSTGRES_PASSWORD" sbm_kanban_db psql -U "$POSTGRES_USER" -d sbm_teste_restore -c "SELECT count(*) FROM ordens_producao;"
docker exec -e PGPASSWORD="$POSTGRES_PASSWORD" sbm_kanban_db dropdb -U "$POSTGRES_USER" sbm_teste_restore
```

## 2. Controle de Custos e Disponibilidade
- **AWS Budgets:** criar orçamento mensal de **US$ 22,00** com alertas de e-mail em **50%**, **80%** e **100%** *(lembrete: Budgets envia alertas, não suspende a conta automaticamente)*.
- **IPv4 estático:** manter sempre anexado à instância (IPv4 estático **desanexado/ocioso** gera cobrança por hora).
- **Monitoramento HTTP:** apontar verificador externo (ex.: UptimeRobot gratuito ou Lightsail alarm) para `GET https://<seu-dominio>/api/health` a cada 5 minutos (`status == "ok"` e `database == "connected"`).
- **Rotação de Logs Docker:** já configurada em `docker-compose.prod.yml` (`max-size: 10m`, `max-file: 3`).
