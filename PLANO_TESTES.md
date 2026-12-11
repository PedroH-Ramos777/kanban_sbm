# Plano de Testes Automatizados — Kanban & Painel de Produção SBM Fundição

> **Objetivo:** Validar de forma automatizada como o sistema se comporta com **várias Ordens de Produção (OPs) simultâneas em diferentes status**, prazos, quantidades de peças, anexos PDF, filtros na tela de operação e paginação/tempo real no Painel TV.
>
> Este documento também serve como guia de continuidade (*handoff*) caso seja executado por etapas ou em sessões/modelos diferentes.

---

## 1. Protocolo de Segurança e Isolamento dos Dados

1. **Testes Backend (`pytest`) e Frontend (`Vitest`):** rodam 100% isolados (SQLite em memória e mocks de navegador). Nunca tocam no PostgreSQL do Docker nem na pasta `storage/pdfs/` real.
2. **Testes E2E (`Playwright`) e Script de Simulação Visual:** quando executados contra o ambiente Docker (`http://localhost`), devem criar apenas registros identificados (ex.: `OP-TESTE-*` ou `SIM-*`) e removê-los automaticamente ao final (`teardown` / `--limpar`), preservando eventuais OPs reais já cadastradas.
3. **Comentários em Português:** todos os arquivos de teste e scripts devem ser comentados em português explicando qual regra de negócio ou comportamento visual cada caso valida.

---

## 2. Quadro de Progresso das Etapas de Teste

- [x] **Etapa T1 — Bateria Backend com Massa Múltipla (`pytest`)**
- [x] **Etapa T2 — Testes Unitários de UI e Carrossel no Frontend (`Vitest` + Testing Library)**
- [x] **Etapa T3 — Testes Ponta a Ponta no Navegador Real contra o Docker (`Playwright`)**
- [x] **Etapa T4 — Script de Simulação Visual de Fábrica (`simular_producao.py`)**

---

## 3. Detalhamento das Etapas

### Etapa T1 — Bateria Backend com Massa Múltipla (`pytest`)
**Objetivo:** Garantir que a API, o cálculo de dias úteis, o semáforo, os filtros e o SSE respondam corretamente com dezenas de OPs simultâneas em todos os cenários.

**Arquivo a criar:**
- `backend/tests/test_cenarios_multiplos.py`

**Matriz de Massa de Teste (15 OPs simultâneas):**
1. **Coluna FAZER (`a_iniciar`, 0% — 4 OPs):**
   - `OP-T01`: atrasada (`-3 dias úteis`), 1 item.
   - `OP-T02`: entrega hoje (`0 dias úteis`), 2 itens.
   - `OP-T03`: em atenção (`2 dias úteis`), 3 itens + observação.
   - `OP-T04`: em dia (`7 dias úteis`), 1 item.
2. **Coluna FAZENDO (`em_producao`, 12.5% a 87.5% — 7 OPs):**
   - `OP-T05`: atrasada (`-5 dias úteis`), apenas Modelagem `em_andamento` (`12.5%`).
   - `OP-T06`: atrasada (`-1 dia útil`), Modelagem `concluido` + Fundição `em_andamento` (`37.5%`).
   - `OP-T07`: entrega hoje (`0 dias úteis`), Modelagem + Fundição `concluido` (`50%`).
   - `OP-T08`: em atenção (`1 dia útil`), Acabamento `em_andamento` (`62.5%`).
   - `OP-T09`: em atenção (`3 dias úteis`), 3 setores concluídos (`75%`).
   - `OP-T10`: em dia (`5 dias úteis`), 6 itens diferentes na mesma OP (`87.5%`) — valida lista grande de peças.
   - `OP-T11`: em dia (`10 dias úteis`), com 2 anexos PDF vinculados.
3. **Coluna FEITO (`concluida`, 100% — 4 OPs):**
   - `OP-T12` e `OP-T13`: concluídas dentro do prazo (`data_conclusao <= data_entrega`).
   - `OP-T14`: concluída fora do prazo original (`data_entrega` no passado, mas todas etapas `concluido`) — valida que OPs concluídas continuam `concluida` e saem das pendências ativas.
   - `OP-T15`: criada concluída e depois reaberta (Pintura volta de `concluido` para `em_andamento`) — valida retorno automático para `em_producao`, `87.5%` e limpeza de `data_conclusao`.

**Asserções obrigatórias:**
- `GET /api/ops` ordena por `data_entrega ASC` (atrasadas no topo).
- `GET /api/ops?status_macro=em_producao` retorna apenas as 7 OPs em produção; `?busca=...` encontra por código, cliente e nome de peça (inclusive na OP com 6 itens).
- `GET /api/painel/tv` retorna exatamente as 11 OPs ativas (`a_iniciar` + `em_producao`), excluindo as 4 concluídas, e bate os contadores de `resumo` (`total_ativas`, `atrasadas`, `entrega_hoje`, `em_atencao`, `em_dia`).
- Feriado cadastrado dinamicamente (`POST /api/feriados`) altera em tempo real os `dias_uteis_restantes` das OPs na consulta seguinte.
- `gerenciador_sse.publicar` entrega eventos simultaneamente para múltiplos assinantes conectados sem perda nem bloqueio.

**Critério de conclusão:**
- `backend/.venv/Scripts/python.exe -m pytest -v` passando 100% dos testes novos e antigos.

---

### Etapa T2 — Testes Unitários de UI e Carrossel no Frontend (`Vitest` + React Testing Library)
**Objetivo:** Validar no código React/TypeScript as regras visuais da TV e da Operação com múltiplas OPs sem depender de navegador pesado.

**Dependências de desenvolvimento a adicionar em `frontend/package.json`:**
- `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, `@testing-library/user-event`, `jsdom`

**Arquivos a criar:**
- `frontend/src/tests/setup.ts` e configuração `test` no `frontend/vite.config.ts`
- `frontend/src/tests/CardOP.test.tsx`:
  - Garante que uma OP com 5+ itens exibe **todos os produtos e quantidades** em `Peças` (sem truncamento/reticências).
  - Garante que os 4 setores aparecem com **nomes completos** (`Modelagem`, `Fundição`, `Acabamento`, `Pintura`), sem prefixos `M:`/`F:` e sem texto `: Pendente`.
  - Valida classes de cor por status (`bg-slate-100` pendente, `bg-orange-500` em andamento, `bg-emerald-600` concluído).
  - Valida que na variante `operacao` clicar no setor dispara `onAvancarEtapa` com o próximo status esperado.
- `frontend/src/tests/PainelTV.test.tsx`:
  - Injeta massa mista (3 OPs em `a_iniciar`, 6 OPs em `em_producao`, 3 OPs em `concluida` sendo 1 delas com `data_entrega` passada).
  - Valida os **5 KPIs** (`Total de OPs = 12`, `Em Produção = 6`, `A Iniciar = 3`, `Concluídas = 3`, `Atrasadas` ignorando a OP já concluída).
  - Valida distribuição correta nas colunas **FAZER**, **FAZENDO** e **FEITO**.
  - Usando `vi.useFakeTimers()`, valida o **carrossel automático** da coluna `FAZENDO` (6 OPs com limite `MAX_CARDS_POR_COLUNA_TV = 4`): exibe `Pág. 1/2` (4 cards) e após `12s` alterna para `Pág. 2/2` (2 cards restantes).
- `frontend/src/tests/Operacao.test.tsx`:
  - Valida que `/operacao` **não** renderiza colunas `FAZER`/`FAZENDO`/`FEITO`, mantendo abas (`Todas`, `Em Produção`, `A Iniciar`, `Concluídas`) com contadores, busca por peça/cliente e grade de cards.

**Critério de conclusão:**
- `npm test` (Vitest) e `npm run build` passando com 0 erros.

---

### Etapa T3 — Testes Ponta a Ponta no Navegador Real contra o Docker (`Playwright`)
**Objetivo:** Validar o sistema completo rodando nos 3 containers (`Nginx + FastAPI + PostgreSQL 16`) em `http://localhost`, incluindo sincronização SSE em tempo real entre `/operacao` e `/tv`.

**Estrutura sugerida:**
- Pasta isolada `e2e/` (ou script Python com `playwright` / Node com `@playwright/test`), executada contra `http://localhost`.

**Cenários E2E obrigatórios:**
1. **Criação e exibição múltipla:** criar via API/UI 10 OPs (`OP-E2E-01` a `OP-E2E-10`) cobrindo `a_iniciar`, `em_producao`, `concluida`, atrasada, entrega hoje e múltiplos itens.
2. **Sincronização em tempo real (2 abas abertas):**
   - Aba 1 aberta em `http://localhost/tv` (`1920x1080`).
   - Aba 2 aberta em `http://localhost/operacao`.
   - Na Aba 2, clicar sequencialmente nos setores de uma OP de `FAZER` até concluir 100% (`FEITO`).
   - Validar que na Aba 1 (`/tv`), **sem recarregar a página**, o card sai de `FAZER` -> entra em `FAZENDO` -> vai para `FEITO` e os 5 KPIs atualizam automaticamente.
3. **Integridade visual na TV (`1920x1080`):**
   - Logo `/logo-sbm.png` carregada (`naturalWidth > 0`).
   - Ausência de rolagem vertical global (`document.documentElement.scrollHeight <= window.innerHeight`).
   - Zero erros no console do navegador (`console.error` / `pageerror`).
4. **Fluxo de Operação e PDF:**
   - Testar abas de filtro e campo de busca em `/operacao`.
   - Anexar PDF em uma OP de teste, abrir no `ModalPDF` e confirmar carregamento do `iframe`.
5. **Limpeza automática:** apagar todas as OPs `OP-E2E-*` no `teardown` para manter o banco limpo.

**Critério de conclusão:**
- Todos os cenários Playwright verdes contra `http://localhost`.

---

### Etapa T4 — Script de Simulação Visual de Fábrica (`scripts/simular_producao.py`)
**Objetivo:** Permitir que você popule rapidamente o sistema real com **15 OPs fictícias variadas** para inspecionar visualmente o comportamento do carrossel na TV, as cores de urgência e os filtros da operação, removendo tudo com um comando ao terminar.

**Arquivo a criar:**
- `scripts/simular_producao.py` (usando `httpx` do `backend/.venv`, apontando por padrão para `http://localhost`):
  - `python scripts/simular_producao.py popular`: cria 15 OPs com prefixo `SIM-001` a `SIM-015` distribuídas entre `FAZER`, `FAZENDO` (com diferentes setores laranja/verde e até 5 peças por OP) e `FEITO`.
  - `python scripts/simular_producao.py limpar`: remove exclusivamente as OPs cujo `codigo_op` começa com `SIM-`, sem encostar em nenhuma OP real.

**Critério de conclusão:**
- Rodar `popular`, observar `/tv` e `/operacao` funcionando em tempo real, e confirmar que `limpar` remove 100% dos registros `SIM-*`.

---

## 4. Registro de Handoff (Atualizar ao Final de Cada Etapa de Teste)

- **Status Atual:** Todas as etapas de testes automatizados (**T1, T2, T3 e T4**) implementadas e aprovadas.
- **Última Etapa Concluída:** `Etapa T4 — Script de Simulação Visual de Fábrica (simular_producao.py)`.
- **Próxima Etapa a Executar:** Nenhuma — bateria completa operacional.
- **Resultados Consolidados:**
  - **Backend (`pytest -v`):** 13/13 testes passando (`test_models_seed.py`, `test_services.py`, `test_api.py`, `test_anexos.py`, `test_cenarios_multiplos.py`).
  - **Frontend (`npm test` / Vitest):** 4/4 testes passando em 3 arquivos (`CardOP.test.tsx`, `PainelTV.test.tsx`, `Operacao.test.tsx`) + `tsc --noEmit && vite build` sem erros.
  - **E2E (`npx playwright test` contra Docker):** 2/2 cenários passando no Edge real contra `http://localhost` (SSE ao vivo entre `/operacao` e `/tv`, carrossel `Pág. 1/2`, 5 peças sem corte, PDF inline e limpeza automática).
  - **Simulador Visual (`scripts/simular_producao.py`):** validado `popular` (15 OPs `SIM-001`..`SIM-015`) e `limpar` (100% removidas preservando `OP-0001`).
- **Ambiente já pronto na máquina:**
  - Python `3.12.10` + `backend/.venv` (`pytest` e `httpx` já instalados).
  - Node.js `v26.15.0` + `frontend/node_modules` instalados.
  - Docker Desktop rodando com `sbm_kanban_db`, `sbm_kanban_api` e `sbm_kanban_web` ativos em `http://localhost`.
