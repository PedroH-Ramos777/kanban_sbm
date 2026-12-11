# Sistema Kanban & Painel de Produção — SBM Fundição

Sistema de gestão à vista em tempo real desenvolvido para a **SBM Fundição** (Conde – PB). O projeto substitui o controle em quadro físico por duas interfaces web sincronizadas:
1. **Painel TV (`/tv`):** Exibição contínua em TV de 50–55" no chão de fábrica com atualização instantânea (zero cliques).
2. **Tela de Operação (`/operacao`):** Cadastro de Ordens de Produção (OP), atualização de etapas por setor, cálculo automático de prazos em dias úteis e visualização rápida de projetos técnicos em PDF.

---

## 1. Stack Tecnológica

* **Backend:** Python 3.12+, FastAPI, Uvicorn, SQLAlchemy 2.0, Pydantic v2.
* **Tempo Real:** Server-Sent Events (SSE) nativo no FastAPI para atualizar o painel da TV sem *polling* ou recarregamento manual.
* **Banco de Dados:** PostgreSQL 16 (rodando localmente na rede da fábrica).
* **Frontend:** React 18+, TypeScript, Vite, Tailwind CSS, Lucide Icons.
* **Infraestrutura:** Docker e Docker Compose (ambiente *On-Premise* local com armazenamento persistente de PDFs).

---

## 2. Regras de Negócio da SBM Fundição

1. **Setores e Avanço Percentual (Peso Igual):**
   * Toda OP passa por 4 etapas fixas: **Modelagem**, **Fusão**, **Acabamento** e **Pintura**.
   * Cada setor vale **25%** do avanço total:
     * `concluido` = **+25%**
     * `em_andamento` = **+12,5%**
     * `pendente` = **0%**
   * Quando os 4 setores estão concluídos (`100%`), a OP muda automaticamente para o status macro `concluida`.
2. **Cálculo de Prazo em Dias Úteis:**
   * A contagem desconsidera sábados, domingos e datas cadastradas na tabela `feriados` (feriados nacionais, da Paraíba e municipais de Conde-PB).
   * **Semáforo de Urgência (limiar de 3 dias úteis):**
     * `> 3 dias úteis`: **Em Dia** (Verde — `"X dias úteis restantes"`)
     * `1 a 3 dias úteis`: **Em Atenção** (Amarelo — `"X dias úteis restantes"`)
     * `0 dias úteis`: **Entrega Hoje** (Laranja — `"Entrega hoje"`)
     * `< 0 dias úteis`: **Atrasado** (Vermelho — `"X dias úteis em atraso"`)
3. **Gestão de Documentos Técnicos (PDF):**
   * Cada OP permite anexar arquivos `.pdf` (desenhos das peças/tampões).
   * Os arquivos são salvos no sistema de arquivos local (`/storage/pdfs`) e servidos com `Content-Disposition: inline` para abertura em modal na tela de operação.
   * Na tela da TV, exibe-se apenas um indicador visual discreto de que há anexo vinculado.
4. **Ordenação e Paginação na TV:**
   * Cards ordenados automaticamente por urgência (`data_entrega ASC`), mantendo ordens atrasadas sempre visíveis no topo.
   * Caso o número de OPs em produção ultrapasse o limite visual da tela (ex.: 6 cards por página), o painel realiza paginação automática (carrossel) a cada poucos segundos.

---

## 3. Estrutura de Diretórios Sugerida

```text
sbm-kanban-producao/
├── docker-compose.yml
├── .env.example
├── .gitignore
├── README.md
├── storage/
│   └── pdfs/                   # Volume persistente para os desenhos técnicos em PDF
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic/                # Migrações do banco de dados
│   └── app/
│       ├── main.py             # Ponto de entrada FastAPI, CORS e rotas
│       ├── config.py           # Leitura das variáveis de ambiente (.env)
│       ├── database.py         # Conexão SQLAlchemy e sessão PostgreSQL
│       ├── models.py           # Tabelas: OrdemProducao, ItemOP, EtapaOP, AnexoOP, Feriado
│       ├── schemas.py          # Schemas Pydantic de entrada e saída
│       ├── services.py         # Cálculo de dias úteis, semáforo e avanço (25%/setor)
│       ├── realtime.py         # Gerenciador de conexões SSE para a TV
│       └── routers/
│           ├── ops.py          # CRUD de OPs e atualização de setores
│           ├── anexos.py       # Upload e visualização inline de PDFs
│           └── painel.py       # Endpoint de resumo da TV e stream SSE
└── frontend/
    ├── Dockerfile
    ├── nginx.conf              # Configuração Nginx para SPA + proxy reverso /api
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── types/
        │   └── op.ts           # Tipagens TypeScript espelhando os schemas do backend
        ├── services/
        │   └── api.ts          # Cliente HTTP (Axios/Fetch) e conexão EventSource (SSE)
        ├── components/
        │   ├── CardOP.tsx      # Card padrão (cliente, datas, obs, tabela de itens, stepper)
        │   ├── ModalOP.tsx     # Formulário de criação/edição + lista dinâmica de itens
        │   └── ModalPDF.tsx    # Visualizador inline de PDF na tela de operação
        └── pages/
            ├── PainelTV.tsx    # Rota /tv (alto contraste, indicadores topo, carrossel)
            └── Operacao.tsx    # Rota /operacao (gestão, filtros, cliques de etapa)
```

---

## 4. Modelagem do Banco de Dados (PostgreSQL)

* **`ordens_producao`**: `id`, `codigo_op` (unique, ex: `OP-0001`), `cliente`, `data_pedido` (`DATE`), `data_entrega` (`DATE`), `data_conclusao` (`DATE`, nullable), `observacoes` (`TEXT`), `status_macro` (`a_iniciar` | `em_producao` | `concluida`), `criado_em`.
* **`itens_op`**: `id`, `op_id` (FK), `produto` (ex: `SBM-600 - ESPUMA`), `quantidade` (`INTEGER`).
* **`etapas_op`**: `id`, `op_id` (FK), `setor` (`modelagem` | `fusao` | `acabamento` | `pintura`), `status` (`pendente` | `em_andamento` | `concluido`), `atualizado_em`.
* **`anexos_op`**: `id`, `op_id` (FK), `nome_original`, `caminho_arquivo`, `criado_em`.
* **`feriados`**: `data` (`DATE` PK), `descricao` (`VARCHAR`).

---

## 5. Configuração Local para Desenvolvimento (Sem Docker)

Caso queira rodar e testar o backend Python diretamente na máquina durante o desenvolvimento:

### 5.1. Criação e Ativação do Ambiente Virtual (`venv`)

```bash
# Navegue até a pasta do backend
cd backend

# Crie o ambiente virtual
python -m venv .venv

# Ative no Linux / macOS:
source .venv/bin/activate

# Ative no Windows (PowerShell):
.venv\Scripts\Activate.ps1

# Instale as dependências
pip install -r requirements.txt
```

**Conteúdo inicial do `backend/requirements.txt`:**
```text
fastapi>=0.115.0
uvicorn[standard]>=0.32.0
sqlalchemy>=2.0.36
psycopg[binary]>=3.2.3
pydantic-settings>=2.6.0
python-multipart>=0.0.17
alembic>=1.14.0
```

### 5.2. Configuração de Variáveis de Ambiente (`.env`)

Crie um arquivo `.env` na raiz do projeto (baseado no `.env.example`):

```env
# Banco de Dados
POSTGRES_DB=sbm_kanban
POSTGRES_USER=sbm_admin
POSTGRES_PASSWORD=troque_esta_senha_local
DATABASE_URL=postgresql+psycopg://sbm_admin:troque_esta_senha_local@db:5432/sbm_kanban

# Aplicação & Fuso Horário (Paraíba)
TZ=America/Fortaleza
STORAGE_PDF_DIR=/app/storage/pdfs
MAX_PDF_SIZE_MB=25
DIAS_UTEIS_ATENCAO=3
```

*(Nota: se rodar o backend fora do Docker apontando para um Postgres local, altere `@db:5432` para `@localhost:5432` no `.env` local).*

---

## 6. Configuração do Docker (Ambiente de Produção Local na SBM)

O sistema será hospedado localmente na rede da fábrica. O `docker-compose.yml` orquestra o banco, a API e o frontend servido via Nginx.

### 6.1. `docker-compose.yml` (Raiz do Projeto)

```yaml
services:
  db:
    image: postgres:16-alpine
    container_name: sbm_kanban_db
    restart: unless-stopped
    environment:
      POSTGRES_DB: ${POSTGRES_DB}
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      TZ: ${TZ}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
      interval: 5s
      timeout: 5s
      retries: 5

  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: sbm_kanban_api
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
    env_file:
      - .env
    volumes:
      - ./storage/pdfs:/app/storage/pdfs
    ports:
      - "8000:8000"

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    container_name: sbm_kanban_web
    restart: unless-stopped
    depends_on:
      - backend
    ports:
      - "80:80"

volumes:
  postgres_data:
```

### 6.2. `backend/Dockerfile`

```dockerfile
FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ./app ./app

RUN mkdir -p /app/storage/pdfs

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 6.3. `frontend/Dockerfile` e `frontend/nginx.conf`

O Nginx serve o build estático do React e redireciona chamadas `/api` para o backend, evitando problemas de CORS e mantendo suporte ao streaming SSE.

**`frontend/Dockerfile`:**
```dockerfile
FROM node:20-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
```

**`frontend/nginx.conf`:**
```nginx
server {
    listen 80;
    server_name _;

    client_max_body_size 25M;

    location / {
        root /usr/share/nginx/html;
        index index.html;
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://backend:8000/api/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;

        # Configurações essenciais para Server-Sent Events (SSE) na TV
        proxy_set_header Connection '';
        proxy_buffering off;
        proxy_cache off;
        chunked_transfer_encoding off;
        proxy_read_timeout 24h;
    }
}
```

### 6.4. Subindo o Sistema no Servidor Local

```bash
# 1. Copie e ajuste as variáveis de ambiente
cp .env.example .env

# 2. Construa e inicie os containers em segundo plano
docker compose up -d --build

# 3. Verifique os logs para garantir que tudo subiu sem erros
docker compose logs -f
```

---

## 7. Configuração da TV (Modo Kiosk 50–55")

1. Conecte um Mini PC (via cabo de rede) à TV de 50–55" na fábrica.
2. Configure o IP fixo do servidor local no roteador da SBM (ex.: `192.168.1.50`).
3. Configure a inicialização automática do sistema operacional para abrir o Google Chrome/Chromium apontando para `http://192.168.1.50/tv` com as flags de tela cheia:
   ```bash
   chrome --kiosk --incognito --disable-pinch --overscroll-history-navigation=0 http://192.168.1.50/tv
   ```
4. A tela de operação poderá ser acessada por qualquer computador ou tablet da rede interna em `http://192.168.1.50/operacao`.