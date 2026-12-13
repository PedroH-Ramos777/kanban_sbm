# Plano de Execução AWS Lightsail — Kanban SBM Fundição

Este documento define o planejamento técnico e financeiro para publicar o **Sistema Kanban de Produção (SBM Fundição)** na **AWS** de forma **profissional, segura e econômica**, aplicando os pilares do **AWS Well-Architected Framework** e as boas práticas de **Cibersegurança** (baseados no material de referência em `treinamento_aws/`).

> **Regra de Ouro da Execução:** Execute **uma etapa por vez**. Só avance para a próxima etapa após validar todos os itens do *Checklist de Validação* e registrar um `git commit` do estado estável.

---

## 1. Diagnóstico do Estado Atual do Repositório

As etapas iniciais de segurança, usabilidade e resiliência **já estão implementadas e validadas localmente** no repositório:

| Bloco | Situação Atual no Código | Arquivos Principais |
| :--- | :--- | :--- |
| **Etapa 1 — Autenticação JWT e RBAC** | **Concluída** (`PyJWT` + `bcrypt`, perfis `admin` e `operador`, rota `/tv` pública somente leitura) | `backend/app/auth.py`, `backend/app/routers/auth.py`, `frontend/src/pages/Login.tsx`, `frontend/src/components/ModalUsuarios.tsx` |
| **Etapa 2 — Auditoria, Logos e Hardening** | **Concluída** (`historico_op`, logomarca WEBP via Pillow, validação `%PDF-` + `nosniff`, rate limit `5/min` no login, `GET /api/health`) | `backend/app/services.py`, `backend/app/routers/anexos.py`, `backend/app/routers/ops.py` |
| **Etapa 3 — Acessibilidade e LGPD** | **Concluída** (WCAG contraste/teclado/`Esc`, `min-h-10`, `aria-label`, `noindex`, `RodapeLGPD.tsx`) | `frontend/src/components/CardOP.tsx`, `frontend/src/components/RodapeLGPD.tsx` |
| **Etapa 4 — Storage Híbrido (Local / Supabase)** | **Concluída para Local/Supabase** (abstração pronta em `storage_provider.py`, ainda sem conector S3/Lightsail) | `backend/app/storage_provider.py`, `backend/app/config.py` |
| **Etapa 5 — Resiliência Offline da TV** | **Concluída** (snapshot `localStorage`, cache local de logos em Data URL/Cache API, `GET /api/painel` a cada 30s, reconexão 10s, cálculo local de dias úteis) | `backend/app/routers/painel.py`, `frontend/src/pages/PainelTV.tsx`, `frontend/src/utils/tvOffline.ts` |

**O que falta para ir à AWS com padrão profissional e baixo custo:**
1. Adicionar suporte a **S3 / Lightsail Object Storage (`boto3`)** no `storage_provider.py` para tirar PDFs e logomarcas do disco da instância.
2. Criar configuração **Docker de Produção** fechando as portas internas (`5432` do PostgreSQL e `8000` do FastAPI) e adicionando **HTTPS automático** com domínio próprio.
3. Configurar **Backups (Regra 3-2-1)**, **Monitoramento** e **Alertas de Custo (AWS Budgets)**.
4. Automatizar testes e deploy controlado (**GitHub Actions**) e validar o **Go-Live** na fábrica em Conde/PB.

---

## 2. Arquitetura AWS Recomendada e Trade-offs de Custo

### Por que AWS Lightsail em vez de EC2 + RDS + ALB?
Seguindo o pilar de **Otimização de Custos** do *AWS Well-Architected Framework*:

| Critério | **Opção A (Recomendada): AWS Lightsail** | **Opção B (Alternativa): EC2 + RDS + ALB + S3** |
| :--- | :--- | :--- |
| **Infraestrutura** | 1 instância Linux (Docker Compose: Nginx/Caddy + FastAPI + PostgreSQL) + Lightsail Object Storage | EC2 + VPC (sub-redes pública/privada) + RDS PostgreSQL + Application Load Balancer + S3 |
| **Custo mensal estimado** | **~US$ 12 a US$ 18/mês** (~R$ 66 a R$ 99/mês com dólar a R$ 5,50) | **~US$ 45 a US$ 85+/mês** (~R$ 250 a R$ 470+/mês) |
| **Armadilhas evitadas** | Sem cobrança surpresa de **NAT Gateway** (~US$ 32/mês + GB), sem cobrança separada de **ALB** (~US$ 18/mês), **IPv4 estático gratuito** enquanto anexado e franquia generosa de tráfego (*egress*) inclusa | Exige NAT Gateway ou endpoints extras, cobra por IPv4 público adicional/hora, cobra por ALB e por GB de saída (*data transfer*) |
| **Trade-off (o que abrimos mão)** | Servidor único (*Single Point of Failure* sem Multi-AZ automático); escala vertical manual | Alta disponibilidade Multi-AZ e escalonamento automático nativos, porém caros para o porte atual da operação |

> **Escolha de Região:**
> - **`sa-east-1` (São Paulo) — Recomendada:** menor latência para Conde/PB (especialmente para o SSE em tempo real da TV e upload de PDFs no 4G) e mantém 100% dos dados corporativos em território brasileiro (simplificando conformidade LGPD).
> - **`us-east-1` (N. Virginia):** alternativa caso queira reduzir custos em serviços fora do pacote fixo (como S3 padrão), exigindo cláusula de transferência internacional caso haja dados pessoais de colaboradores.

### Orçamento Mensal Estimado (Lightsail `sa-east-1`)

| Recurso | Especificação Sugerida | Estimativa USD/mês | Estimativa BRL/mês (R$ 5,50) |
| :--- | :--- | ---: | ---: |
| **Instância Lightsail Linux** | 2 vCPUs, 2 GB RAM, 60 GB SSD, IPv4 estático anexado | ~US$ 12,00 | ~R$ 66,00 |
| **Lightsail Object Storage (ou S3)** | Bucket privado (100 GB / planos econômicos para PDFs, logos e backups) | ~US$ 3,00 – 5,00 | ~R$ 16,50 – 27,50 |
| **Snapshots Automáticos** | Backup do disco da instância (retenção semanal) | ~US$ 2,00 – 3,00 | ~R$ 11,00 – 16,50 |
| **Domínio (Registro.br / Route 53)** | `.com.br` (~R$ 40/ano) | ~US$ 0,60 | ~R$ 3,30 |
| **Total Estimado** | *Sem impostos/IOF; confirmar valores no console AWS antes de contratar* | **~US$ 18 – 21/mês** | **~R$ 97 – 113/mês** |

---

## 3. Segurança Aplicada (Modelo de Responsabilidade Compartilhada)

No Lightsail, a AWS protege o hardware e o data center (**segurança *DA* nuvem**), e a SBM protege o sistema operacional, rede, aplicação e dados (**segurança *NA* nuvem**):

1. **Redução de Superfície de Ataque (Firewall):**
   - Abrir para a internet (`0.0.0.0/0`) **apenas** `80/TCP` (redirect HTTPS) e `443/TCP` (HTTPS).
   - **Nunca publicar** a porta `5432` (PostgreSQL) nem a `8000` (FastAPI) no `docker-compose` de produção nem no firewall do Lightsail.
   - Restringir a porta `22/TCP` (SSH) **apenas ao IP fixo do administrador** (ou usar o console SSH via navegador autenticado com MFA na conta AWS), com **autenticação apenas por chave SSH** (`PasswordAuthentication no`).
2. **Princípio do Menor Privilégio (IAM):**
   - Criar um usuário/chave IAM específico apenas para o bucket privado de PDFs/logos (`s3:PutObject`, `s3:GetObject`, `s3:DeleteObject` restritos ao bucket do projeto — sem permissão de administrador na conta AWS).
   - Bloquear 100% do acesso público ao bucket (*Block Public Access*); o acesso a PDFs e logos continua acontecendo via URLs pré-assinadas temporárias (`60 min`) geradas pelo backend após validar JWT/acesso.
3. **Proteção da Conta Root AWS:**
   - Ativar **MFA (autenticação em dois fatores)** na conta Root e criar um usuário IAM administrativo para o dia a dia.

---

## 4. Plano de Execução Passo a Passo

### Etapa 6A — Suporte a S3 / Lightsail Object Storage no Backend (`boto3`)
**Objetivo:** Permitir que o backend grave PDFs, logomarcas e leia URLs assinadas diretamente de um bucket privado na AWS (compatível com **Amazon S3** e **Lightsail Object Storage**), mantendo o modo `local` funcionando no Docker da fábrica.

#### O que implementar
1. Adicionar `boto3>=1.35.0` em `backend/requirements.txt`.
2. Em `backend/app/config.py`, adicionar seleção explícita de provedor:
   - `STORAGE_PROVIDER`: `"local"` | `"supabase"` | `"s3"` (padrão automático: `"local"` se vazio).
   - `AWS_REGION` (ex.: `sa-east-1`), `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_BUCKET_NAME` (ou `AWS_BUCKET_PDFS` / `AWS_BUCKET_LOGOS` com prefixos `pdfs/` e `logos/` em um único bucket para economizar!), e `S3_ENDPOINT_URL` (opcional, necessário caso use endpoint específico do Lightsail Bucket ou compatível S3).
3. Evoluir `backend/app/storage_provider.py` mantendo a mesma interface (`salvar_arquivo`, `gerar_url_assinada`, `remover_arquivo`) para rotear para `boto3` quando `STORAGE_PROVIDER=s3`:
   - Salvar PDFs em `pdfs/<uuid>.pdf` com `ContentType="application/pdf"` e logos em `logos/<uuid>.webp` com `ContentType="image/webp"`.
   - Gerar URLs pré-assinadas (`generate_presigned_url("get_object", ...)`) com expiração de `3600` segundos (60 min).
4. Criar script simples `backend/scripts/migrar_storage_s3.py` (idempotente) para enviar arquivos locais de `./storage/` para o bucket quando for migrar dados existentes.
5. Criar testes unitários em `backend/tests/test_etapa6a_s3.py` mockando `boto3` (upload, URL assinada de 60 min, remoção e fallback local).

#### Checklist de Validação (Etapa 6A)
- [ ] `pytest -v` passa 100% (incluindo `test_etapa6a_s3.py`).
- [ ] Docker local continua rodando sem chaves AWS (`STORAGE_PROVIDER=local`).
- [ ] Bucket privado na AWS bloqueia acesso anônimo HTTP `403`, mas `GET /api/anexos/{id}/visualizar` e `GET /api/ops/{id}/logo` redirecionam para URL assinada válida.
- [ ] `git commit` realizado.

#### Prompt para o Antigravity (Etapa 6A)
> "Execute a Etapa 6A de `PLANO_EXECUCAO_SBM_AWS_LIGHTSAIL.md`. Adicione `boto3` em `backend/requirements.txt`, configure `STORAGE_PROVIDER` (`local`, `supabase`, `s3`) e variáveis AWS em `backend/app/config.py`, e evolua `backend/app/storage_provider.py` para gravar/ler/excluir PDFs e logomarcas em um bucket S3/Lightsail privado usando prefixos `pdfs/` e `logos/` e URLs pré-assinadas de 60 minutos. Crie testes mockando o `boto3` em `backend/tests/test_etapa6a_s3.py` e valide o `pytest`."

---

### Etapa 6B — Docker de Produção, Proxy HTTPS e Hardening da Rede
**Objetivo:** Preparar a stack para rodar atrás de um domínio HTTPS real no Lightsail sem expor o banco de dados ou a API diretamente na internet.

#### O que implementar
1. Criar `docker-compose.prod.yml` herdando/substituindo o `docker-compose.yml` para produção:
   - Remover `ports:` de `db` (`5432`) e de `backend` (`8000`) — comunicação apenas na rede interna privada do Docker.
   - Usar **Caddy** (ou Nginx + Certbot) como proxy reverso na frente do frontend/backend expondo apenas `80:80` e `443:443` com **HTTPS Let's Encrypt automático** e `proxy_buffering off` / `flush_interval -1` para o SSE (`/api/painel/stream`).
   - Configurar `uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1` (manter **1 worker** porque o `gerenciador_sse` atual é em memória do processo — múltiplos workers exigiriam pub/sub externo como Redis/Postgres LISTEN).
   - Definir limites de memória (`mem_limit`) nos containers para evitar que um pico derrube o servidor de 2 GB RAM.
2. Provisionar na instância Ubuntu LTS do Lightsail (`sa-east-1`):
   - Configurar **1 GB ou 2 GB de Swap** (`/swapfile`) como proteção contra picos de build/memória.
   - Ativar firewall do Lightsail (`80`, `443` públicos; `22` restrito por IP) e `ufw` + `unattended-upgrades` no Ubuntu.
   - Subir com `.env` de produção (senhas fortes, `JWT_SECRET_KEY` de 64 caracteres, `FRONTEND_URL=https://kanban.sbmfundicao.com.br`).

#### Checklist de Validação (Etapa 6B)
- [ ] Portas `5432` e `8000` não estão acessíveis externamente pelo IP público do Lightsail.
- [ ] Acesso via `https://<seu-dominio>/tv` e `https://<seu-dominio>/operacao` com cadeado TLS válido.
- [ ] Login, criação de OP, upload de PDF/logo e atualização em tempo real na TV (SSE < 3s) funcionando via HTTPS.
- [ ] `git commit` realizado.

#### Prompt para o Antigravity (Etapa 6B)
> "Execute a Etapa 6B de `PLANO_EXECUCAO_SBM_AWS_LIGHTSAIL.md`. Crie `docker-compose.prod.yml` e a configuração de proxy reverso com HTTPS automático (Caddy ou Nginx+Certbot) sem expor as portas `5432` e `8000` externamente, garantindo streaming SSE sem buffering em `/api/painel/stream`, `client_max_body_size 25M` e `restart: unless-stopped`. Documente o passo a passo de provisionamento do Ubuntu LTS no Lightsail (swap 2GB, firewall, Docker e `.env`)."

---

### Etapa 7 — Backups (Regra 3-2-1), Monitoramento e Controle de Custos
**Objetivo:** Garantir recuperação rápida em caso de falha da instância e evitar surpresas na fatura AWS.

#### O que implementar
1. **Backup Diário Automatizado (Regra 3-2-1):**
   - Criar script `scripts/backup_postgres_s3.sh` executando `pg_dump` comprimido (`gzip`) do container `sbm_kanban_db`, opcionalmente criptografado (`gpg`/`openssl`), e enviando ao bucket privado na subpasta `backups/db/` com política de ciclo de vida (*Lifecycle Rule*: manter 30 dias e expirar antigos).
   - Agendar no `cron` da instância (ex.: `02:00` da madrugada, fora do expediente).
   - Ativar **Snapshots Automáticos** do disco da instância no console do Lightsail (ex.: retenção de 7 dias).
2. **Monitoramento e Alertas de Orçamento:**
   - Configurar **AWS Budgets** com alerta por e-mail em 50%, 80% e 100% do teto mensal (ex.: US$ 22/mês). *(Lembrete: AWS Budgets envia alertas, não bloqueia cobranças automaticamente).*
   - Configurar alerta de disponibilidade no Lightsail / UptimeRobot gratuito monitorando `GET https://<dominio>/api/health` a cada 5 minutos.
3. **Teste de Restauração (RPO / RTO):**
   - Testar a restauração de um `.sql.gz` em um banco local/temporário e documentar o comando exato de recuperação (meta sugerida: **RPO <= 24h**, **RTO <= 1h**).

#### Checklist de Validação (Etapa 7)
- [ ] Script `backup_postgres_s3.sh` executado com sucesso e arquivo visível no bucket privado.
- [ ] Restauração do backup validada em ambiente de teste.
- [ ] Snapshots automáticos e AWS Budgets ativos.
- [ ] `git commit` realizado.

#### Prompt para o Antigravity (Etapa 7)
> "Execute a Etapa 7 de `PLANO_EXECUCAO_SBM_AWS_LIGHTSAIL.md`. Crie o script `scripts/backup_postgres_s3.sh` para gerar dump diário comprimido do PostgreSQL via Docker e enviar para o bucket S3/Lightsail (`backups/db/`), além do procedimento documentado de restauração (RPO/RTO) e rotação de logs Docker (`json-file` max-size)."

---

### Etapa 8 — CI/CD Controlado, Teste de Carga e Go-Live na Fábrica
**Objetivo:** Automatizar validações antes de qualquer deploy e certificar o funcionamento real no chão de fábrica em Conde/PB.

#### O que implementar
1. **Pipeline GitHub Actions (`.github/workflows/ci-deploy.yml`):**
   - Rodar `pytest` (backend) + `npm test -- --run` e `npm run build` (frontend) a cada `push`/`PR` na `main`.
   - Job de deploy manual/aprovado (*workflow_dispatch* ou ambiente `production` com aprovação) conectado via SSH ao Lightsail para atualizar código, rodar `alembic upgrade head` com segurança e reiniciar os containers.
2. **Teste de Fogo na Fábrica (Conde – PB):**
   - Criar 2 usuários reais (1 Admin + 1 Operador) e conferir o registro de autoria em `historico_op`.
   - Criar OP com PDF + logomarca via celular no **4G** e medir o tempo de aparição na TV (< 3 segundos).
   - Desconectar a internet da TV por **2 minutos**: verificar que os cards e logomarcas continuam na tela, o selo muda para `OFFLINE (última att: HH:MM)`, e ao religar a internet volta para `AO VIVO` sem F5.

#### Checklist Final (Go-Live)
- [ ] CI verde no GitHub (`pytest` + `vitest` + `tsc`).
- [ ] Fluxo completo validado no 4G + TV da fábrica.
- [ ] Queda de rede simulada por 2 minutos recuperada automaticamente.
- [ ] Backup e restauração conferidos.
- [ ] Tag de release criada (`v1.0.0-aws`).

---

## 5. Mapa de Variáveis de Ambiente (Produção AWS Lightsail)

| Variável | Exemplo / Observação | Onde Usar |
| :--- | :--- | :--- |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | Credenciais do PostgreSQL interno ao Docker | Backend & DB |
| `DATABASE_URL` | `postgresql+psycopg://sbm_admin:<senha>@db:5432/sbm_kanban` | Backend |
| `STORAGE_PROVIDER` | `s3` (em nuvem AWS) ou `local` (na fábrica) | Backend |
| `AWS_REGION` | `sa-east-1` | Backend |
| `AWS_BUCKET_NAME` | `sbm-kanban-arquivos-privado` | Backend |
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | Chave IAM restrita apenas ao bucket acima | Backend |
| `S3_ENDPOINT_URL` | Opcional (preencher apenas se usar endpoint customizado) | Backend |
| `JWT_SECRET_KEY` | String aleatória forte de 64 caracteres | Backend |
| `INITIAL_ADMIN_LOGIN` / `INITIAL_ADMIN_PASSWORD` | Credenciais do primeiro admin (usado apenas no seed inicial) | Backend |
| `FRONTEND_URL` | `https://kanban.sbmfundicao.com.br` | Backend (CORS) |
| `TZ` | `America/Fortaleza` | Backend & DB |
| `VITE_API_URL` | Deixar vazio (mesma origem via proxy `/api`) | Frontend |
