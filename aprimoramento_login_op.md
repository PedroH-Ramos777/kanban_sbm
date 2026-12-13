# Plano de Execução em Etapas Controladas — SBM Fundição

Este documento organiza a evolução do **Sistema Kanban de Produção (SBM Fundição)** em fases incrementais e seguras. O objetivo é transformar o MVP funcional em um sistema profissional, multiusuário, auditável e pronto para operar em nuvem gratuita (**Vercel + Render + Supabase**) com resiliência às oscilações de internet de Conde/Jacumã (PB).

> **Regra de Ouro da Execução:** Execute **uma etapa por vez**. Só avance para a próxima fase após marcar todos os itens do *Checklist de Validação* e fazer um `git commit` do estado estável.

# PARTE 1 — Segurança, Auditoria, Funcionalidades e Conformidade (Ambiente Local)

Antes de expor o sistema na internet pública, todas as travas de segurança, rastreabilidade por usuário, exibição da logomarca do cliente e usabilidade devem ser implementadas e testadas localmente.

## Etapa 1: Autenticação Multiusuário (JWT/RBAC) e Gestão de Contas

**Objetivo:** Permitir que vários colaboradores acessem o sistema com contas individuais, controlando permissões por perfil e mantendo a TV da fábrica fácil de operar sem precisar digitar senha no controle remoto.

### O que implementar

1. **Tabela `usuarios` e Hashing:**
   * Criar tabela `usuarios` (`id`, `nome`, `login` único, `senha_hash`, `perfil` ENUM `['ADMIN', 'OPERADOR']`, `ativo` boolean default `true`, `criado_em`).
   * Utilizar `passlib` com **Argon2** ou **bcrypt** para armazenar senhas (nunca em texto plano).
   * Criar *seed* automático na inicialização do FastAPI: se a tabela `usuarios` estiver vazia, criar o primeiro `ADMIN` usando `INITIAL_ADMIN_LOGIN` e `INITIAL_ADMIN_PASSWORD` das variáveis de ambiente.

2. **Perfis de Acesso (RBAC):**
   * `ADMIN` (gestão): acesso total (CRUD de OPs, exclusão, gestão de feriados e gerenciamento de usuários).
   * `OPERADOR` (chão de fábrica/PCP): cria, edita e avança etapas (`Modelagem`, `Fusão`, `Acabamento`, `Pintura`) e anexa PDFs/logomarcas, sem gerenciar contas.
   * `painel_tv`: acesso somente leitura (`GET`) liberado via token fixo de dispositivo (`TV_READ_TOKEN` passado na URL, ex.: `/tv?k=sbm_fabrica_2026`).

3. **Telas de Login (`/login`) e Usuários (`/operacao`):**
   * Criar tela `/login` seguindo o `DESIGN_SYSTEM.md` (validando senha e `ativo = true`).
   * Exibir o nome do usuário logado e botão **Sair** no cabeçalho de `/operacao`.
   * Criar aba/tela simples de **Usuários** visível apenas para `ADMIN` (listar, criar, redefinir senha e ativar/desativar contas, sem exclusão física).

### Checklist de Validação (Etapa 1)

* [ ] Tentar acessar `POST /api/ops` ou `PATCH /api/ops/{id}` sem token retorna `401 Unauthorized`.
* [ ] Login em `/login` gera token JWT válido (`id`, `nome`, `perfil`) e redireciona para `/operacao`.
* [ ] Usuário `ADMIN` consegue cadastrar um novo `OPERADOR` e desativá-lo (usuário inativo é bloqueado no login).
* [ ] A rota `/tv?k=<TV_READ_TOKEN>` carrega os cards normalmente sem pedir login, mas bloqueia qualquer tentativa de escrita.

### Prompt para o Antigravity (Etapa 1)

> "Leia `SEGURANCA_E_CONFORMIDADE.md` e `PLANO_EXECUCAO_EVOLUCAO.md` (Etapa 1). Implemente autenticação multiusuário com JWT no FastAPI: crie a tabela `usuarios` (id, nome, login único, senha_hash com bcrypt/Argon2, perfil `ADMIN`/`OPERADOR`, ativo, criado_em) e um seed automático do primeiro ADMIN via `INITIAL_ADMIN_LOGIN` e `INITIAL_ADMIN_PASSWORD`. Proteja todas as rotas de escrita exigindo JWT via `Depends(get_current_user)` e crie endpoints restritos a `ADMIN` para listar, criar, redefinir senha e ativar/desativar usuários. Para `/tv` e SSE, valide `TV_READ_TOKEN` apenas para leitura. No frontend, crie `/login`, exiba o usuário logado com botão Sair em `/operacao` e adicione a tela de gestão de Usuários apenas para `ADMIN`."

## Etapa 2: Blindagem da API, Auditoria (`historico_op`) e Logomarca do Cliente

**Objetivo:** Garantir rastreabilidade de quem criou ou alterou cada OP, blindar o upload de arquivos e adicionar o upload/exibição da **Logomarca / Nomenclatura do Cliente** (impressa nas tampas de bueiro) nos cards da TV.

### O que implementar

1. **Trilha de Auditoria (`historico_op`):**
   * Adicionar `criado_por_id` (FK), `atualizado_por_id` (FK) e `atualizado_em` em `ordens_producao`.
   * Criar tabela `historico_op` (`id`, `op_id`, `usuario_id`, `acao`, `detalhes`, `criado_em` em UTC).
   * Extrair o autor sempre do JWT no backend (nunca aceitar `usuario_id` do body) e gravar automaticamente a cada criação de OP, edição de prazo/campos, mudança de setor e upload/remoção de PDF ou logomarca.
   * No frontend (`/operacao`), adicionar aba/modal **Histórico de Alterações** nos detalhes da OP (data/hora `pt-BR`, responsável e descrição).

2. **Upload Seguro de PDFs:**
   * Validar assinatura mágica (`%PDF-`), limitar tamanho máximo (`25 MB`), renomear arquivo via `UUID` e servir com `X-Content-Type-Options: nosniff`.

3. **Logomarca / Nomenclatura do Cliente (Tampa de Bueiro):**
   * Adicionar coluna opcional `logo_nomenclatura_path` (`TEXT`, nullable) em `ordens_producao`.
   * Aceitar `PNG`, `JPG`, `JPEG` e `WEBP` até `5 MB`, validar o arquivo real e usar **Pillow** no backend para remover metadados EXIF e redimensionar proporcionalmente para no máximo `400x400 px` (formato `WEBP` ou `PNG` leve), salvando em `./storage/logos/`.
   * Em `/operacao`: adicionar campo opcional **"Logomarca do Cliente (Nomenclatura da Tampa)"** separado do PDF, com suporte a clique, *drag & drop*, **colar da área de transferência (`onPaste` / `Ctrl+V`)** e preview imediato com botões Substituir/Remover.
   * Em `/tv`: quando a OP possuir logomarca, dividir a área central do card (entre o cliente e a barra de progresso) em 2 colunas — lista de peças à esquerda (~60%) e container da logomarca à direita (~40%) com `bg-white border border-slate-200 rounded-lg p-2 flex items-center justify-center` e imagem `object-contain max-h-28 w-full`. Sem logomarca, a lista de peças ocupa 100% da largura.

4. **Rate Limiting, Healthcheck e Dependências:**
   * Aplicar limite de requisições (`slowapi`) na rota `/api/auth/login` (ex.: 5 tentativas/minuto por IP).
   * Criar rota `GET /api/health` testando conexão com o PostgreSQL (`SELECT 1`).
   * Rodar `pip-audit` no backend e `npm audit` no frontend.

### Checklist de Validação (Etapa 2)

* [ ] Enviar um arquivo `.txt` renomeado para `.pdf` é rejeitado com `400 Bad Request`.
* [ ] Criar uma OP, avançar uma etapa ou anexar uma logomarca grava registros em `historico_op` com o usuário autenticado e aparece no histórico em `/operacao`.
* [ ] Colar uma imagem com `Ctrl+V` no formulário de OP exibe preview, salva versão otimizada (<= 400x400 px) e exibe a logo alinhada à direita no card da TV sem distorção.
* [ ] OPs sem logomarca continuam ocupando 100% da largura do card na TV.
* [ ] `GET /api/health` retorna `200 OK` com `{"status": "ok", "database": "connected"}`.

### Prompt para o Antigravity (Etapa 2)

> "Execute a Etapa 2 do `PLANO_EXECUCAO_EVOLUCAO.md`. No backend FastAPI: 1) Adicione `criado_por_id`, `atualizado_por_id` e `atualizado_em` em `ordens_producao` e crie a tabela `historico_op` registrando automaticamente criações, edições, mudanças de setor e anexos usando o usuário do JWT; 2) Valide assinatura mágica `%PDF-`, limite de 25MB e UUID no upload de PDFs; 3) Adicione `logo_nomenclatura_path` em `ordens_producao`, recebendo PNG/JPG/WEBP (até 5MB), otimizando com Pillow para no máximo 400x400px (WEBP/PNG) em `./storage/logos/`; 4) Adicione rate limiting no login e crie `GET /api/health`. No frontend: adicione a aba 'Histórico' nos detalhes da OP em `/operacao`, o campo 'Logomarca do Cliente' com suporte a `Ctrl+V` (`onPaste`) e preview, e atualize o `CardOP` em `/tv` para exibir a logomarca em layout de 2 colunas (60% peças / 40% logo com `object-contain max-h-28`) quando presente."

## Etapa 3: Acessibilidade Industrial (WCAG) e Conformidade LGPD

**Objetivo:** Garantir uso confortável em tablets/PCs na fábrica (mesmo com operadores usando luvas ou apenas teclado) e adequar o sistema às normas corporativas da LGPD.

### O que implementar

1. **Acessibilidade e Usabilidade (Frontend):**
   * Garantir navegação 100% por teclado nos formulários (`ModalOP`): `Tab` entre campos, `Enter` para adicionar item/salvar e `Esc` para fechar modais (`ModalOP` e `ModalPDF`).
   * Adicionar anéis de foco visíveis (`focus-visible:ring-2 focus-visible:ring-orange-500`) e altura mínima de `40px` (`min-h-10`) nos botões clicáveis em `/operacao`.
   * Revisar contraste de texto nos badges (`Em Dia`, `Em Atenção`, `Atrasado`) para razão mínima de `4.5:1`.
   * Adicionar `aria-label` em todos os botões que contenham apenas ícones (editar, excluir, fechar modal, ver histórico).

2. **Conformidade LGPD Corporativa:**
   * Adicionar rodapé discreto em `/login` e `/operacao`: *"SBM Fundição — Conde/PB • Sistema Corporativo de Uso Restrito"* + link *"Normas Internas e Privacidade"*.
   * Criar modal simples explicando que as movimentações de OPs são registradas para rastreabilidade produtiva e que o sistema coleta apenas dados mínimos de acesso.
   * Garantir que a inativação de usuários (`ativo = false`) preserve intacto o histórico em `historico_op`.
   * Adicionar `<meta name="robots" content="noindex, nofollow">` no `index.html`.

### Checklist de Validação (Etapa 3)

* [ ] É possível abrir o `ModalOP`, preencher uma OP completa, adicionar 2 peças, salvar e fechar usando apenas o teclado.
* [ ] Todos os botões de ícone possuem `aria-label` e foco visível.
* [ ] Rodapé institucional e modal de Normas Internas/Privacidade exibidos corretamente em `/login` e `/operacao`.

### Prompt para o Antigravity (Etapa 3)

> "Execute a Etapa 3 do `PLANO_EXECUCAO_EVOLUCAO.md`. Revise os componentes `ModalOP`, `ModalPDF` e `CardOP` para suportar navegação completa por teclado (`Tab`, `Enter`, `Esc`), foco visível (`focus-visible:ring-2`), altura mínima `min-h-10` nos botões de `/operacao` e `aria-label` em ícones. Adicione `noindex, nofollow` no `index.html` e um rodapé discreto em `/login` e `/operacao` com a identificação da SBM Fundição e um modal de Normas Internas e Privacidade."

# PARTE 2 — Arquitetura de Hospedagem em Nuvem Gratuita (Custo R$ 0)

Com o sistema seguro, multiusuário e auditável, iniciamos a adaptação para rodar fora do PC local utilizando **Vercel (Frontend)**, **Render (Backend)** e **Supabase (PostgreSQL + Storage)**.

## Etapa 4: Migração do Banco, PDFs e Logomarcas para o Supabase

**Objetivo:** Substituir o banco local e as pastas `./storage/pdfs` e `./storage/logos` (que seriam apagadas no plano gratuito do Render) pelo **Supabase PostgreSQL** e **Supabase Storage**.

### O que implementar

1. **Configuração no Painel do Supabase:**
   * Criar projeto gratuito no Supabase (região *South America — São Paulo*).
   * Criar dois *Buckets* privados no Supabase Storage: `desenhos-op` (PDFs técnicos) e `logos-nomenclatura` (imagens otimizadas das tampas).
   * Copiar a `DATABASE_URL` usando a porta **6543 (Transaction Pooler)** para evitar esgotamento de conexões no plano gratuito.
   * Copiar `SUPABASE_URL` e `SUPABASE_SERVICE_KEY` (uso exclusivo no backend).

2. **Adaptação no Backend (FastAPI):**
   * Adicionar o pacote `supabase` ao `requirements.txt`.
   * Refatorar o upload de PDFs para enviar ao bucket `desenhos-op` e gerar **URL assinada temporária** (60 minutos) ao clicar em "Ver PDF".
   * Refatorar o upload de logomarcas para enviar a imagem já otimizada pelo Pillow ao bucket `logos-nomenclatura` e retornar URL assinada (ou proxy autenticado) no payload de `/api/painel` e `/api/ops`.

3. **Configuração de CORS Dinâmico:**
   * Ler a variável `FRONTEND_URL` no `main.py` para liberar requisições apenas do domínio oficial da Vercel (e `localhost` em desenvolvimento).

### Checklist de Validação (Etapa 4)

* [ ] Backend local conectado à `DATABASE_URL` do Supabase cria as tabelas (`usuarios`, `ordens_producao`, `historico_op`, etc.) e grava OPs normalmente.
* [ ] Upload de PDF aparece no bucket `desenhos-op` e upload de logomarca aparece no bucket `logos-nomenclatura` no Supabase.
* [ ] PDFs abrem em `/operacao` e logomarcas aparecem corretamente nos cards de `/tv`.

### Prompt para o Antigravity (Etapa 4)

> "Execute a Etapa 4 do `PLANO_EXECUCAO_EVOLUCAO.md`. Substitua o salvamento local (`./storage/pdfs` e `./storage/logos`) pela integração com o **Supabase Storage** usando o SDK oficial `supabase` em Python, `SUPABASE_URL` e `SUPABASE_SERVICE_KEY`. Envie PDFs para o bucket privado `desenhos-op` (com URL assinada de 60 min na leitura) e as logomarcas otimizadas para o bucket `logos-nomenclatura`. Configure também o CORS no `main.py` lendo a variável `FRONTEND_URL`."

## Etapa 5: Resiliência Offline da TV (Conde / Jacumã) e Keep-Alive

**Objetivo:** Garantir que a TV da fábrica nunca mostre tela branca, erro de rede ou ícones de logomarca quebrados durante quedas de internet e que mantenha o backend do Render acordado durante todo o expediente.

### O que implementar

1. **Cache Local Silencioso (`localStorage` + Cache de Logomarcas):**
   * Na rota `/tv`, salvar o último JSON válido de OPs e feriados no `localStorage` junto com o timestamp da última sincronização.
   * Armazenar as logomarcas otimizadas (15–35 KB) no cache local do navegador (`Cache API` ou Data URL no snapshot offline) para que continuem visíveis mesmo se a internet cair ou uma URL assinada expirar durante a queda.
   * Ao abrir a página (inclusive durante o *Cold Start* de ~45s do Render pela manhã), renderizar imediatamente os dados do cache com aviso discreto `"Sincronizando servidor..."`.

2. **Estratégia Híbrida (SSE + Polling 30s):**
   * Manter o SSE para atualizações instantâneas quando um operador alterar uma OP.
   * Adicionar *polling* leve (`GET /api/painel`) a cada **30 segundos** para manter o servidor do Render continuamente acordado enquanto a TV estiver ligada.

3. **Modo Offline Anti-F5 e Cálculo Local:**
   * Se o SSE e o polling falharem, **nunca chamar `window.location.reload()`**.
   * Manter todos os cards e logomarcas visíveis a partir do cache, trocar o selo `"AO VIVO"` do cabeçalho por `"OFFLINE (última att: HH:MM)"` (cor âmbar) e tentar reconectar a cada 10 segundos.
   * Reavaliar localmente no navegador o cálculo de **dias úteis** e o alerta de **3 dias úteis ("Em Atenção")**.

### Checklist de Validação (Etapa 5)

* [ ] Desconectar a internet do computador com a rota `/tv` aberta mantém todos os cards e logomarcas visíveis e muda o selo para `OFFLINE (última att: HH:MM)`.
* [ ] Reconectar a internet restaura automaticamente o selo `AO VIVO` e sincroniza novas OPs sem recarregar a página.

### Prompt para o Antigravity (Etapa 5)

> "Execute a Etapa 5 do `PLANO_EXECUCAO_EVOLUCAO.md` na rota `/tv`. Salve sempre o último payload válido de OPs e feriados no `localStorage` e faça cache local das imagens de logomarca dos clientes (via Cache API ou Data URL) para que não quebrem offline. Implemente sincronização híbrida: SSE para tempo real + polling a cada 30 segundos (para manter a API acordada). Em caso de falha de rede ou cold start, nunca chame `window.location.reload()`; mantenha os cards do cache visíveis, altere o indicador do topo para `OFFLINE (última att: HH:MM)` e tente reconectar a cada 10 segundos."

## Etapa 6: Deploy Controlado (Render + Vercel) e Teste de Fogo

**Objetivo:** Publicar o sistema em produção com custo zero, validar todas as variáveis de ambiente e configurar a TV da fábrica.

### Passo a Passo do Deploy

1. **Subir o Backend no Render (Web Service Free):**
   * Conectar o repositório GitHub apontando para a pasta `backend`.
   * *Build Command:* `pip install -r requirements.txt`
   * *Start Command:* `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   * Cadastrar as variáveis de ambiente (ver Anexo abaixo) e testar `https://<sua-api>.onrender.com/api/health`.

2. **Subir o Frontend na Vercel:**
   * Conectar o mesmo repositório apontando para a pasta `frontend` (Framework: `Vite`).
   * Cadastrar `VITE_API_URL=https://<sua-api>.onrender.com`.
   * Criar `frontend/vercel.json` para redirecionar rotas SPA (`/tv`, `/operacao`, `/login`) para `index.html`.
   * Atualizar a variável `FRONTEND_URL` no Render com a URL final gerada pela Vercel.

3. **Configurar a TV na Fábrica (Conde - PB):**
   * Abrir `https://<seu-app>.vercel.app/tv?k=<TV_READ_TOKEN>` em tela cheia (ou modo Kiosk no Mini PC/TV Box).

### Checklist de Validação Final (Go-Live)

* [ ] Login com dois usuários diferentes em `/operacao` pelo celular (4G) cria uma OP com PDF e logomarca do cliente, registrando o autor correto em `historico_op`.
* [ ] A OP e a logomarca da tampa aparecem na TV da fábrica em menos de 3 segundos.
* [ ] Desligar o roteador/Wi-Fi da TV por 2 minutos não trava o painel nem quebra a logomarca; ao religar, ele volta para `AO VIVO` sozinho.
* [ ] Rotina de backup semanal do banco Supabase conferida.

## Anexo: Mapa de Variáveis de Ambiente (Produção)

| Plataforma | Variável | Exemplo / Observação |
| :--- | :--- | :--- |
| **Render (Backend)** | `DATABASE_URL` | `postgresql+psycopg://postgres.<id>:<senha>@aws-0-sa-east-1.pooler.supabase.com:6543/postgres` |
| **Render (Backend)** | `SUPABASE_URL` | `https://<id-projeto>.supabase.co` |
| **Render (Backend)** | `SUPABASE_SERVICE_KEY` | Chave `service_role` (secreta, nunca expor no frontend) |
| **Render (Backend)** | `JWT_SECRET_KEY` | String aleatória forte de 64 caracteres |
| **Render (Backend)** | `INITIAL_ADMIN_LOGIN` | Login inicial do primeiro administrador (usado apenas no seed) |
| **Render (Backend)** | `INITIAL_ADMIN_PASSWORD` | Senha inicial forte do primeiro administrador |
| **Render (Backend)** | `TV_READ_TOKEN` | Token fixo de leitura da TV (ex.: `sbm_tv_2026_x9k2`) |
| **Render (Backend)** | `FRONTEND_URL` | `https://sbm-kanban.vercel.app` |
| **Render (Backend)** | `TZ` | `America/Fortaleza` |
| **Vercel (Frontend)** | `VITE_API_URL` | `https://sbm-kanban-api.onrender.com` |