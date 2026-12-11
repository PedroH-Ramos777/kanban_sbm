# Plano de Execução por Etapas — Kanban & Painel de Produção SBM Fundição

> **Objetivo deste documento:** Servir como guia mestre e protocolo de passagem de bastão (*handoff*) entre sessões e modelos de IA. Se os créditos de um modelo acabarem no meio do caminho, o próximo modelo deve ler [`guia_de_arquitetura_e_setup_kanban_sbm_fundi_o.md`](./guia_de_arquitetura_e_setup_kanban_sbm_fundi_o.md) e este arquivo, verificar o **Quadro de Progresso** abaixo e retomar exatamente da próxima etapa ou subtarefa pendente.

---

## 1. Protocolo de Continuidade (Handoff entre Modelos)

Ao iniciar uma nova sessão para continuar este projeto, o modelo deve seguir esta ordem:
1. Ler a seção **Quadro de Progresso** e o **Registro de Handoff** ao final deste documento.
2. Conferir os arquivos já criados no workspace antes de gerar ou sobrescrever qualquer código.
3. Executar apenas a etapa atual por completo (ou a subtarefa marcada como `em_andamento`), rodar os testes/validações da etapa e só então marcá-la como concluída (`[x]`).
4. Atualizar o **Quadro de Progresso** e o **Registro de Handoff** ao final de cada etapa concluída (ou caso esteja chegando perto de finalizar uma sessão).

---

## 2. Padrão Obrigatório de Código e Comentários (Para Manutenção Própria)

Todo código gerado neste projeto (Python e TypeScript/React) deve seguir estas regras para que você consiga entender e alterar parâmetros por conta própria no futuro:

1. **Idioma dos comentários:** Todos os comentários explicativos e docstrings devem ser escritos em **português claro e direto**.
2. **Cabeçalho por arquivo:** Todo arquivo novo deve começar com um breve bloco explicando **qual é a responsabilidade daquele arquivo** e **onde mexer caso queira mudar algo comum**.
3. **Constantes de negócio centralizadas e comentadas:** Valores ajustáveis (ex.: peso de 25% por setor, limiar de 3 dias úteis, 6 cards por página na TV, tempo de rotação do carrossel em segundos, tamanho máximo de PDF) devem ficar em constantes nomeadas no topo dos arquivos ou em `.env` / `config.py`, com comentário explicando o efeito de alterar o número.
4. **Explicação do "Porquê" em regras críticas:**
   - Cálculo de dias úteis (exclusão de fins de semana + tabela `feriados`).
   - Mudança automática de `status_macro` ao concluir/reabrir etapas.
   - Headers de SSE (`Cache-Control`, `X-Accel-Buffering`, reconexão no frontend).
   - Validação de PDF e `Content-Disposition: inline`.
5. **Funções pequenas e legíveis:** Evitar blocos gigantes ou abstrações exageradas. Preferir nomes explícitos (`calcular_dias_uteis`, `classificar_urgencia`, `avancar_status_etapa`).

---

## 3. Quadro de Progresso Geral

- [x] **Etapa 0 — Infraestrutura Base, Ambiente e Estrutura de Pastas**
- [x] **Etapa 1 — Banco de Dados, Modelos SQLAlchemy, Migrações (Alembic) e Seed de Feriados**
- [x] **Etapa 2 — Regras de Negócio e Schemas Pydantic (Dias Úteis, Semáforo e Progresso)**
- [x] **Etapa 3 — API REST (CRUD de OPs, Etapas, Feriados) e Tempo Real (SSE)**
- [x] **Etapa 4 — Gestão de Anexos PDF (Upload Seguro e Visualização Inline)**
- [x] **Etapa 5 — Setup do Frontend (React + Vite + Tailwind) e Camada de API/SSE**
- [x] **Etapa 6 — Tela de Operação (`/operacao`) e Modais (Cadastro/Edição e PDF)**
- [x] **Etapa 7 — Painel TV (`/tv`) com Carrossel, Alto Contraste e Tempo Real**
- [x] **Etapa 8 — Containerização (Docker, Nginx, Volumes) e Validação Ponta a Ponta**

---

## 4. Detalhamento das Etapas

### Etapa 0 — Infraestrutura Base, Ambiente e Estrutura de Pastas
**Objetivo:** Criar a estrutura inicial do repositório, arquivos de configuração, variáveis de ambiente e `README.md` com instruções de uso.

**Arquivos a criar:**
- `.gitignore` (ignorar `.env`, `.venv`, `__pycache__`, `node_modules`, `dist`, `storage/pdfs/*` mantendo `.gitkeep`)
- `.env.example` e `.env` (baseados na seção 5.2 do guia de arquitetura)
- `storage/pdfs/.gitkeep`
- `backend/requirements.txt` (incluir também `pytest` e `httpx` para testes automatizados locais)
- `README.md` (resumo de como subir com Docker e como rodar em dev local)

**Critério de conclusão:**
- Estrutura de pastas criada conforme o guia.
- Ambiente virtual Python (`.venv`) opcionalmente testado com `pip install -r backend/requirements.txt` ou validado no sistema.

---

### Etapa 1 — Banco de Dados, Modelos SQLAlchemy, Migrações (Alembic) e Seed de Feriados
**Objetivo:** Configurar a leitura de `.env`, conexão com PostgreSQL e todas as tabelas do sistema com relacionamentos e cascatas corretos.

**Arquivos a criar:**
- `backend/app/__init__.py`
- `backend/app/config.py` (usando `pydantic-settings`: `DATABASE_URL`, `TZ`, `STORAGE_PDF_DIR`, `MAX_PDF_SIZE_MB`, `DIAS_UTEIS_ATENCAO`)
- `backend/app/database.py` (`engine`, `SessionLocal`, `Base`, dependência `get_db`)
- `backend/app/models.py`:
  - `OrdemProducao` (`ordens_producao`)
  - `ItemOP` (`itens_op`, cascade delete)
  - `EtapaOP` (`etapas_op`, cascade delete, 4 setores fixos: `modelagem`, `fusao`, `acabamento`, `pintura`)
  - `AnexoOP` (`anexos_op`, cascade delete)
  - `Feriado` (`feriados`)
- `backend/alembic.ini` e `backend/alembic/` (migração inicial gerada e revisada)
- `backend/app/seed.py` (script/função idempotente para popular feriados nacionais fixos/móveis e feriados da Paraíba / Conde-PB, além de dados de exemplo opcionais para testes)

**Decisões técnicas já fechadas:**
- Enums explícitos no Python (`str, Enum`) para `StatusMacro` (`a_iniciar`, `em_producao`, `concluida`), `SetorProducao` (`modelagem`, `fusao`, `acabamento`, `pintura`) e `StatusEtapa` (`pendente`, `em_andamento`, `concluido`).
- `codigo_op` único (ex.: `OP-0001`), com geração automática opcional se o usuário não informar manualmente, ou validação de unicidade amigável (`409 Conflict`).

**Critério de conclusão:**
- Modelos e migração inicial criados sem erros de importação.
- Ao rodar contra PostgreSQL (ou SQLite em teste unitário), todas as tabelas são criadas e o seed de feriados roda de forma idempotente.

---

### Etapa 2 — Regras de Negócio e Schemas Pydantic
**Objetivo:** Implementar e testar unitariamente toda a lógica pura da SBM Fundição antes de expor rotas HTTP.

**Arquivos a criar:**
- `backend/app/schemas.py` (schemas de entrada/saída com Pydantic v2 para OP, Item, Etapa, Anexo, Feriado e Resumo do Painel TV)
- `backend/app/services.py`:
  - `calcular_avanco_percentual(etapas)`: `concluido = 25.0`, `em_andamento = 12.5`, `pendente = 0.0`.
  - `determinar_status_macro(etapas)`:
    - Todas `pendente` -> `a_iniciar` (`data_conclusao = None`)
    - Todas `concluido` -> `concluida` (`data_conclusao = hoje em America/Fortaleza`, preservando se já concluída)
    - Caso intermediário -> `em_producao` (`data_conclusao = None`)
  - `calcular_dias_uteis(data_origem, data_entrega, feriados_set)`: conta dias úteis entre a data atual (no fuso `America/Fortaleza`) e `data_entrega`, desconsiderando sábados, domingos e feriados. Retorna positivo (faltam X dias), `0` (entrega hoje) ou negativo (X dias de atraso).
  - `classificar_semaforo(dias_uteis, limiar_atencao=3)`:
    - `> limiar_atencao` -> `em_dia` (verde, `"X dias úteis restantes"`)
    - `1 <= d <= limiar_atencao` -> `atencao` (amarelo, `"X dias úteis restantes"`)
    - `0` -> `hoje` (laranja, `"Entrega hoje"`)
    - `< 0` -> `atrasado` (vermelho, `"X dias úteis em atraso"`)
- `backend/tests/test_services.py` (testes unitários cobrindo fins de semana, feriados em Conde-PB, prazos negativos/zero/positivos e cálculo de 0% a 100%)

**Critério de conclusão:**
- `pytest` passando 100% nos testes de `services.py`.

---

### Etapa 3 — API REST e Tempo Real (SSE)
**Objetivo:** Construir os endpoints da API, integração com PostgreSQL e o barramento SSE para atualizar a TV instantaneamente.

**Arquivos a criar:**
- `backend/app/realtime.py`:
  - Gerenciador de assinantes em memória (`asyncio.Queue` por cliente conectado).
  - Método `broadcast(evento, dados)` chamado após qualquer criação, edição, exclusão, mudança de etapa ou anexo de OP.
  - Heartbeat periódico (ex.: a cada 20s) para evitar queda silenciosa de conexão em rede local/Nginx.
- `backend/app/routers/ops.py`:
  - `GET /api/ops` (filtros opcionais: `status_macro`, `busca` por cliente/código/produto, ordenação por `data_entrega ASC`)
  - `POST /api/ops` (cria OP + itens + as 4 etapas iniciais como `pendente`)
  - `GET /api/ops/{op_id}`
  - `PUT /api/ops/{op_id}` (atualiza dados gerais e lista de itens)
  - `PATCH /api/ops/{op_id}/etapas/{setor}` (atualiza status da etapa, recalcula `status_macro` e `data_conclusao`, emite evento SSE)
  - `DELETE /api/ops/{op_id}` (remove OP, anexos físicos do disco e emite evento SSE)
- `backend/app/routers/painel.py`:
  - `GET /api/painel/tv` (retorna apenas OPs não concluídas — `a_iniciar` e `em_producao` — ordenadas por `data_entrega ASC`, mais contadores de resumo do topo: total em produção, atrasadas, entrega hoje, em atenção, em dia)
  - `GET /api/painel/stream` (stream SSE enviando evento inicial e atualizações em tempo real)
- `backend/app/routers/feriados.py` (complemento prático para o usuário cadastrar/remover feriados pela interface ou API sem mexer direto no banco):
  - `GET /api/feriados`, `POST /api/feriados`, `DELETE /api/feriados/{data}`
- `backend/app/main.py`: inicialização do FastAPI, CORS configurável, inclusão dos routers, endpoint `GET /api/health`.
- `backend/tests/test_api.py` (testes de integração dos endpoints principais)

**Critério de conclusão:**
- `uvicorn app.main:app` sobe sem erros.
- Swagger (`/docs`) funcional e `pytest` passando em `test_services.py` e `test_api.py`.

---

### Etapa 4 — Gestão de Anexos PDF (Upload e Visualização Inline)
**Objetivo:** Permitir anexar desenhos técnicos em PDF nas OPs com segurança, limite de tamanho e abertura direta em modal no navegador.

**Arquivos a criar:**
- `backend/app/routers/anexos.py`:
  - `POST /api/ops/{op_id}/anexos`: valida extensão `.pdf`, cabeçalho `%PDF`, e limite `MAX_PDF_SIZE_MB` (25 MB); gera nome seguro no disco (UUID + sanitização) para evitar colisão e path traversal; grava em `STORAGE_PDF_DIR` e registra em `anexos_op`; dispara evento SSE (para a TV atualizar o ícone discreto de anexo).
  - `GET /api/anexos/{anexo_id}/visualizar`: retorna `FileResponse` com `media_type="application/pdf"` e header `Content-Disposition: inline; filename="..."`.
  - `DELETE /api/anexos/{anexo_id}`: remove registro no banco e apaga o arquivo no disco; dispara evento SSE.
- `backend/tests/test_anexos.py` (testes de upload válido, rejeição de arquivo não-PDF, rejeição acima do limite, visualização inline e remoção).

**Critério de conclusão:**
- Upload, visualização inline (`Content-Disposition: inline`) e remoção de PDFs validados por testes automatizados.

---

### Etapa 5 — Setup do Frontend e Camada de Comunicação
**Objetivo:** Inicializar o projeto React + TypeScript + Vite + Tailwind CSS + Lucide Icons e espelhar todos os tipos e chamadas da API.

**Arquivos a criar:**
- `frontend/package.json`, `frontend/tsconfig.json`, `frontend/vite.config.ts` (com proxy `/api` para `http://localhost:8000` em desenvolvimento)
- `frontend/index.html` (título, idioma `pt-BR`, fonte legível para TV e desktop)
- `frontend/tailwind.config.js` / `frontend/src/index.css`
- `frontend/src/types/op.ts` (interfaces espelhando `schemas.py` com comentários)
- `frontend/src/services/api.ts` (funções tipadas para OPs, Etapas, Anexos, Feriados, Painel TV e classe/hook `conectarStreamPainel` usando `EventSource` com reconexão automática)
- `frontend/src/App.tsx` e `frontend/src/main.tsx` (roteamento simples para `/tv`, `/operacao` e redirecionamento padrão de `/` para `/operacao`)

**Critério de conclusão:**
- `npm run build` executa sem erros de TypeScript ou Vite.

---

### Etapa 6 — Tela de Operação (`/operacao`) e Modais
**Objetivo:** Construir a interface completa de gestão diária para computadores e tablets da fábrica.

**Arquivos a criar/atualizar:**
- `frontend/src/components/CardOP.tsx`:
  - Modo reutilizável (`variante="operacao" | "tv"`): exibe código da OP, cliente, datas de pedido/entrega, badge do semáforo, barra de progresso (0% a 100%), observações, tabela de itens (`produto` e `quantidade`), stepper das 4 etapas (Modelagem, Fusão, Acabamento, Pintura) e indicador/botões de PDF.
  - Na variante `operacao`, clicar em um setor alterna ou seleciona rapidamente o status (`pendente` -> `em_andamento` -> `concluido`) com atualização imediata.
- `frontend/src/components/ModalOP.tsx`:
  - Formulário de criação/edição de OP com lista dinâmica de itens (adicionar/remover linhas de produto + quantidade) e upload/remoção de PDFs anexados.
- `frontend/src/components/ModalPDF.tsx`:
  - Visualizador inline (`<iframe>` ou `<object>`) apontando para `/api/anexos/{id}/visualizar`, com botão de abrir em nova aba caso necessário.
- `frontend/src/pages/Operacao.tsx`:
  - Filtros por status macro (`Em Produção`, `A Iniciar`, `Concluídas`, `Todas`), busca por código/cliente/produto, botão "+ Nova OP", atalho rápido para abrir `/tv` e modal simples para consultar/cadastrar feriados municipais/estaduais.

**Critério de conclusão:**
- Build limpo (`npm run build`).
- Fluxo completo testado no navegador: criar OP -> anexar PDF -> visualizar PDF no modal -> avançar etapas até 100% -> conferir mudança automática para `concluida`.

---

### Etapa 7 — Painel TV (`/tv`) com Carrossel e Tempo Real
**Objetivo:** Construir a tela de gestão à vista para TV de 50–55" em modo kiosk, com alto contraste, leitura à distância e zero interação manual.

**Arquivos a criar/atualizar:**
- `frontend/src/pages/PainelTV.tsx`:
  - Cabeçalho fixo com nome **SBM Fundição**, relógio/data atual (fuso local), indicador de status da conexão SSE (`Ao Vivo` / `Reconectando...`) e contadores de resumo (Total Ativas, Atrasadas, Entrega Hoje, Em Atenção, Em Dia).
  - Grid de cards (constante configurável, padrão `CARDS_POR_PAGINA = 6`) ordenados por urgência (atrasadas sempre no topo).
  - Carrossel automático quando houver mais de 1 página (constante configurável, padrão `INTERVALO_CARROSSEL_SEGUNDOS = 12`), com indicador visual de página (`Página 1 de 3`) e barra sutil de progresso da troca.
  - Indicador discreto de anexo PDF no card (sem botões interativos de edição).
  - Atualização instantânea via SSE (`EventSource`) sem reload da página.

**Critério de conclusão:**
- Build limpo (`npm run build`).
- Teste em dois navegadores/abas lado a lado: alterar uma etapa em `/operacao` reflete imediatamente em `/tv`.

---

### Etapa 8 — Containerização (Docker, Nginx) e Validação Ponta a Ponta
**Objetivo:** Empacotar toda a aplicação para rodar *On-Premise* no servidor local da fábrica.

**Arquivos a criar:**
- `docker-compose.yml` (conforme seção 6.1 do guia)
- `backend/Dockerfile` (conforme seção 6.2 do guia, garantindo execução da migração Alembic no startup ou entrypoint comentado)
- `frontend/Dockerfile` e `frontend/nginx.conf` (conforme seção 6.3 do guia, com suporte a SSE sem buffering e `client_max_body_size 25M`)
- `scripts/entrypoint_backend.sh` (ou comando claro para rodar `alembic upgrade head` + `seed` de feriados + `uvicorn`)

**Critério de conclusão:**
- `docker compose up -d --build` sobe os 3 containers (`db`, `backend`, `frontend`) saudáveis.
- Teste ponta a ponta via Nginx na porta `80`: `/operacao`, `/tv`, upload/visualização de PDF e SSE funcionando após reinício do container (persistência no volume `postgres_data` e `./storage/pdfs`).

---

## 5. Pontos de Atenção e Premissas Adotadas

1. **Acesso em rede local (sem login na v1):** Conforme o guia, a operação roda na rede interna da fábrica sem autenticação de usuário. Caso futuramente queira senha simples na tela `/operacao`, basta adicionar um middleware/Basic Auth ou PIN na Etapa 3/6.
2. **Feriados de Conde-PB e Paraíba:** Na Etapa 1, serão pré-cadastrados feriados nacionais, o feriado estadual da Paraíba (05 de agosto — Fundação do Estado) e espaço comentado no `seed.py` (além da tela/API de feriados) para confirmar e incluir feriados municipais específicos de Conde-PB (ex.: emancipação política / padroeira).
3. **Ciclo de clique nas etapas (`/operacao`):** O clique no setor seguirá o ciclo `pendente -> em_andamento -> concluido -> pendente` (ou seleção direta por menu/botão), permitindo corrigir eventuais cliques acidentais.

---

## 6. Registro de Handoff (Atualizar ao Final de Cada Etapa)

- **Status Atual:** Projeto 100% concluído, containerizado e validado ponta a ponta (`db`, `backend` e `frontend` rodando no Docker na porta `80`).
- **Última Etapa Concluída:** `Etapa 8 — Containerização (Docker, Nginx, Volumes) e Validação Ponta a Ponta`.
- **Pendência Final de Validação (Docker):** Nenhuma — todas as etapas foram executadas e validadas.
- **Validações executadas e aprovadas:**
  - Backend `pytest -v`: **11/11 testes passando** (`test_models_seed.py`, `test_services.py`, `test_api.py`, `test_anexos.py`).
  - Frontend (`npm run build` local e no Docker): `tsc --noEmit` e `vite build` concluídos com `0` erros.
  - Docker Compose (`docker compose up -d --build`): `sbm_kanban_db` (PostgreSQL 16 healthy), `sbm_kanban_api` (Alembic `0001_estrutura_inicial` + `80` feriados populados) e `sbm_kanban_web` (Nginx porta `80`) no ar.
  - Teste ponta a ponta via Nginx (`http://localhost`): `/operacao` (`200`), `/tv` (`200`), `/api/health`, `/api/feriados` (`80` registros), criação de OP, upload e persistência de PDF em `./storage/pdfs`, visualização `inline`, avanço de etapa (`12.5%` / `em_producao`), `/api/painel/tv`, stream SSE `/api/painel/stream` e limpeza da OP de teste.
- **URLs ativas neste PC:** `http://localhost/operacao` e `http://localhost/tv`.
