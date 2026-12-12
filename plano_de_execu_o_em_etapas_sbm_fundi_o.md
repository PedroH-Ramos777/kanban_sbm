# Plano de Execução em Etapas Controladas — SBM Fundição

Este documento organiza a evolução do **Sistema Kanban de Produção (SBM Fundição)** em fases incrementais e seguras. O objetivo é transformar o MVP funcional em um sistema profissional, seguro e pronto para operar em nuvem gratuita (**Vercel + Render + Supabase**) com resiliência às oscilações de internet de Conde/Jacumã (PB).

> **Regra de Ouro da Execução:** Execute **uma etapa por vez**. Só avance para a próxima fase após marcar todos os itens do *Checklist de Validação* e fazer um `git commit` do estado estável.

---

# PARTE 1 — Segurança, Acessibilidade e Conformidade (Ambiente Local)

Antes de expor o sistema na internet pública, todas as travas de segurança, rastreabilidade e usabilidade devem ser implementadas e testadas localmente.

---

## Etapa 1: Autenticação (JWT/RBAC) e Proteção de Rotas
**Objetivo:** Impedir que pessoas não autorizadas criem, editem ou excluam Ordens de Produção, mantendo a TV da fábrica fácil de operar sem precisar digitar senha no controle remoto.

### O que implementar
1. **Tabela `usuarios` e Hashing:**
   * Criar tabela `usuarios` (`id`, `nome`, `email`, `senha_hash`, `perfil`, `ativo`, `criado_em`).
   * Utilizar `passlib` com **Argon2** ou **bcrypt** para armazenar senhas (nunca em texto plano).
   * Criar um script de *seed* inicial para gerar o primeiro usuário `admin` via variáveis de ambiente (`ADMIN_USER` e `ADMIN_PASSWORD`).
2. **Perfis de Acesso (RBAC):**
   * `admin`: acesso total (CRUD de OPs, exclusão, gestão de feriados e usuários).
   * `operador`: avança etapas (`Modelagem`, `Fusão`, `Acabamento`, `Pintura`) e visualiza PDFs.
   * `painel_tv`: acesso somente leitura (`GET`) liberado via token fixo de dispositivo (`TV_READ_TOKEN` passado na URL, ex.: `/tv?k=sbm_fabrica_2026`).
3. **Tela de Login (`/login`):**
   * Criar tela limpa seguindo o `DESIGN_SYSTEM.md` para autenticar o acesso à rota `/operacao`.

### Checklist de Validação (Etapa 1)
- [ ] Tentar acessar `POST /api/ops` ou `PATCH /api/ops/{id}` sem token retorna `401 Unauthorized`.
- [ ] Login em `/login` gera token JWT válido e redireciona para `/operacao`.
- [ ] A rota `/tv?k=<TV_READ_TOKEN>` carrega os cards normalmente sem pedir login, mas bloqueia qualquer tentativa de escrita.

### Prompt para o Antigravity (Etapa 1)
> "Leia `SEGURANCA_E_CONFORMIDADE.md` e `PLANO_EXECUCAO_EVOLUCAO.md` (Etapa 1). Implemente autenticação JWT no FastAPI com hashing de senhas (bcrypt/Argon2) e perfis `admin` e `operador`. Proteja todas as rotas de escrita (`/api/ops`, `/api/feriados`, `/api/anexos`) exigindo JWT. Para a rota `/tv` e o stream SSE, valide um `TV_READ_TOKEN` via query param/header para leitura apenas. No frontend, crie a tela `/login` seguindo o `DESIGN_SYSTEM.md` e proteja a rota `/operacao`."

---

## Etapa 2: Blindagem da API, Upload Seguro de PDF e Auditoria
**Objetivo:** Proteger contra ataques comuns (SQL Injection, XSS, arquivos maliciosos) e garantir rastreabilidade de quem alterou cada OP no chão de fábrica.

### O que implementar
1. **Segurança no Upload de PDFs:**
   * Validar a assinatura binária (magic bytes `%PDF-`) no backend antes de salvar o arquivo.
   * Limitar o tamanho máximo (ex.: `25 MB`) e renomear o arquivo salvo usando `UUID` (evitando sobrescrita ou *path traversal*).
   * Adicionar cabeçalho `X-Content-Type-Options: nosniff` nas respostas.
2. **Trilha de Auditoria (`historico_movimentacoes`):**
   * Registrar automaticamente `usuario_id`, `op_id`, `acao` (ex.: `CRIAR_OP`, `AVANCAR_ETAPA`, `ANEXAR_PDF`), `detalhes` (antes/depois) e `data_hora`.
   * Nunca gravar senhas ou tokens JWT nos logs do servidor.
3. **Rate Limiting e Healthcheck:**
   * Aplicar limite de requisições (`slowapi`) na rota `/api/login` (ex.: 5 tentativas por minuto por IP).
   * Criar rota `GET /api/health` retornando status da API e teste de conexão com o banco (`SELECT 1`).
4. **Auditoria de Dependências:**
   * Rodar `pip-audit` no backend e `npm audit` no frontend e corrigir vulnerabilidades críticas.

### Checklist de Validação (Etapa 2)
- [ ] Enviar um arquivo `.txt` renomeado para `.pdf` é rejeitado com erro `400 Bad Request`.
- [ ] Alterar uma etapa de `Modelagem` grava um registro na tabela `historico_movimentacoes` com o usuário logado.
- [ ] `GET /api/health` retorna `200 OK` com `{"status": "ok", "database": "connected"}`.

### Prompt para o Antigravity (Etapa 2)
> "Execute a Etapa 2 do `PLANO_EXECUCAO_EVOLUCAO.md`. No backend FastAPI: 1) Valide a assinatura mágica `%PDF-`, limite de 25MB e renomeação via UUID no upload de anexos; 2) Crie a tabela `historico_movimentacoes` registrando automaticamente criações de OP e mudanças de setor com o usuário autenticado; 3) Adicione rate limiting na rota de login e crie o endpoint `GET /api/health` testando a conexão com o PostgreSQL."

---

## Etapa 3: Acessibilidade Industrial (WCAG) e Conformidade LGPD
**Objetivo:** Garantir uso confortável em tablets/PCs na fábrica (mesmo com operadores usando luvas ou apenas teclado) e adequar o sistema às normas corporativas da LGPD.

### O que implementar
1. **Acessibilidade e Usabilidade (Frontend):**
   * Garantir navegação 100% por teclado nos formulários (`ModalOP`): `Tab` entre campos, `Enter` para adicionar item/salvar e `Esc` para fechar modais (`ModalOP` e `ModalPDF`).
   * Adicionar anéis de foco visíveis (`focus-visible:ring-2 focus-visible:ring-orange-500`) e altura mínima de `40px` (`min-h-10`) nos botões clicáveis em `/operacao`.
   * Revisar contraste de texto nos badges (`Em Dia`, `Em Atenção`, `Atrasado`) para razão mínima de `4.5:1`.
   * Adicionar `aria-label` em todos os botões que contenham apenas ícones (editar, excluir, fechar modal).
2. **Conformidade LGPD Corporativa:**
   * Adicionar rodapé discreto em `/login` e `/operacao`: *"SBM Fundição — Conde/PB • Sistema Corporativo de Uso Restrito"* + link *"Normas Internas e Privacidade"*.
   * Criar modal simples explicando que as movimentações de OPs são registradas para rastreabilidade produtiva e que o sistema coleta apenas dados mínimos de acesso.
   * Permitir inativar usuários (`ativo = false`) sem excluir seu histórico de movimentações nas OPs antigas.
   * Adicionar `<meta name="robots" content="noindex, nofollow">` no `index.html` para evitar indexação em buscadores.

### Checklist de Validação (Etapa 3)
- [ ] É possível abrir o `ModalOP`, preencher uma OP completa, adicionar 2 peças, salvar e fechar usando apenas o teclado.
- [ ] Todos os botões de ícone possuem `aria-label` e foco visível.
- [ ] Rodapé institucional e modal de Normas Internas/Privacidade exibidos corretamente em `/login` e `/operacao`.

### Prompt para o Antigravity (Etapa 3)
> "Execute a Etapa 3 do `PLANO_EXECUCAO_EVOLUCAO.md`. Revise os componentes `ModalOP`, `ModalPDF` e `CardOP` para suportar navegação completa por teclado (`Tab`, `Enter`, `Esc`), foco visível (`focus-visible:ring-2`), altura mínima `min-h-10` nos botões de `/operacao` e `aria-label` em ícones. Adicione `noindex, nofollow` no `index.html` e um rodapé discreto em `/login` e `/operacao` com a identificação da SBM Fundição e um modal de Normas Internas e Privacidade."

---

# PARTE 2 — Arquitetura de Hospedagem em Nuvem Gratuita (Custo R$ 0)

Com o sistema seguro e auditável, iniciamos a adaptação para rodar fora do PC local utilizando **Vercel (Frontend)**, **Render (Backend)** e **Supabase (PostgreSQL + Storage de PDFs)**.

---

## Etapa 4: Migração do Banco e PDFs para o Supabase
**Objetivo:** Substituir o banco local e a pasta `./storage/pdfs` (que seria apagada no plano gratuito do Render) pelo **Supabase PostgreSQL** e **Supabase Storage**.

### O que implementar
1. **Configuração no Painel do Supabase:**
   * Criar projeto gratuito no Supabase (região *South America — São Paulo*).
   * Criar um *Bucket* **privado** no Supabase Storage chamado `desenhos-op`.
   * Copiar a `DATABASE_URL` usando a porta **6543 (Transaction Pooler)** para evitar esgotamento de conexões no plano gratuito.
   * Copiar `SUPABASE_URL` e `SUPABASE_SERVICE_KEY` (uso exclusivo no backend).
2. **Adaptação no Backend (FastAPI):**
   * Adicionar o pacote `supabase` ao `requirements.txt`.
   * Refatorar o router `anexos.py`: ao receber um PDF válido, fazer upload direto para o bucket `desenhos-op` via SDK Python (`supabase.storage.from_("desenhos-op").upload(...)`) e salvar apenas o `storage_path` no PostgreSQL.
   * Na rota de visualização do PDF, gerar uma **URL assinada temporária** válida por 60 minutos (`create_signed_url(path, 3600)`) e retorná-la para o `ModalPDF`.
3. **Configuração de CORS Dinâmico:**
   * Ler a variável `FRONTEND_URL` no `main.py` para liberar requisições apenas do domínio oficial da Vercel (e `localhost` em desenvolvimento).

### Checklist de Validação (Etapa 4)
- [ ] Backend local conectado à `DATABASE_URL` do Supabase cria as tabelas e grava OPs normalmente.
- [ ] Upload de um PDF aparece no bucket privado `desenhos-op` dentro do painel do Supabase.
- [ ] Clicar em "Ver PDF" em `/operacao` abre o desenho técnico via URL assinada temporária.

### Prompt para o Antigravity (Etapa 4)
> "Execute a Etapa 4 do `PLANO_EXECUCAO_EVOLUCAO.md`. Substitua o salvamento local de PDFs (`./storage/pdfs`) pela integração com o **Supabase Storage** usando o SDK oficial `supabase` em Python. O upload deve enviar o arquivo para o bucket privado `desenhos-op` usando `SUPABASE_URL` e `SUPABASE_SERVICE_KEY`. A rota de leitura deve retornar uma URL assinada temporária de 60 minutos. Configure também o CORS no `main.py` lendo a variável `FRONTEND_URL`."

---

## Etapa 5: Resiliência Offline da TV (Conde / Jacumã) e Keep-Alive
**Objetivo:** Garantir que a TV da fábrica nunca mostre tela branca ou erro de rede durante quedas de internet e que mantenha o backend do Render acordado durante todo o expediente.

### O que implementar
1. **Cache Local Silencioso (`localStorage`):**
   * Na rota `/tv`, salvar o último JSON válido de OPs e feriados no `localStorage` junto com o timestamp da última sincronização.
   * Ao abrir a página (inclusive durante o *Cold Start* de ~45s do Render pela manhã), renderizar imediatamente os dados do `localStorage` com um aviso discreto `"Sincronizando servidor..."`.
2. **Estratégia Híbrida (SSE + Polling 30s):**
   * Manter o SSE para atualizações instantâneas quando o operador mexer em uma OP.
   * Adicionar um *polling* leve (`GET /api/painel`) a cada **30 segundos**. Isso evita que proxies da nuvem derrubem a conexão silenciosamente e mantém o servidor do Render continuamente acordado enquanto a TV estiver ligada.
3. **Modo Offline Anti-F5 e Cálculo Local:**
   * Se o SSE e o polling falharem, **nunca chamar `window.location.reload()`**.
   * Manter todos os cards na tela a partir do cache, trocar o selo `"AO VIVO"` do cabeçalho por `"OFFLINE (última att: HH:MM)"` (cor âmbar) e tentar reconectar a cada 10 segundos em segundo plano.
   * Reavaliar localmente no navegador o cálculo de **dias úteis** e o alerta de **3 dias úteis ("Em Atenção")** na virada de meia-noite ou a cada minuto.

### Checklist de Validação (Etapa 5)
- [ ] Desconectar a internet do computador com a rota `/tv` aberta mantém todos os cards visíveis e muda o selo para `OFFLINE (última att: HH:MM)`.
- [ ] Reconectar a internet restaura automaticamente o selo `AO VIVO` e sincroniza novas OPs sem precisar recarregar a página.

### Prompt para o Antigravity (Etapa 5)
> "Execute a Etapa 5 do `PLANO_EXECUCAO_EVOLUCAO.md` na rota `/tv`. Salve sempre o último payload válido de OPs e feriados no `localStorage`. Implemente sincronização híbrida: SSE para tempo real + polling a cada 30 segundos (para manter a API acordada). Em caso de falha de rede ou cold start, nunca chame `window.location.reload()`; mantenha os cards do cache visíveis, altere o indicador do topo para `OFFLINE (última att: HH:MM)` e tente reconectar a cada 10 segundos."

---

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
- [ ] Login em `/operacao` pelo celular (4G) cria uma OP com PDF anexado.
- [ ] A OP aparece na TV da fábrica em menos de 3 segundos.
- [ ] Desligar o roteador/Wi-Fi da TV por 2 minutos não trava o painel; ao religar, ele volta para `AO VIVO` sozinho.
- [ ] Rotina de backup semanal do banco Supabase conferida.

---

## Anexo: Mapa de Variáveis de Ambiente (Produção)

| Plataforma | Variável | Exemplo / Observação |
| :--- | :--- | :--- |
| **Render (Backend)** | `DATABASE_URL` | `postgresql+psycopg://postgres.<id>:<senha>@aws-0-sa-east-1.pooler.supabase.com:6543/postgres` |
| **Render (Backend)** | `SUPABASE_URL` | `https://<id-projeto>.supabase.co` |
| **Render (Backend)** | `SUPABASE_SERVICE_KEY` | Chave `service_role` (secreta, nunca expor no frontend) |
| **Render (Backend)** | `JWT_SECRET_KEY` | String aleatória forte de 64 caracteres |
| **Render (Backend)** | `ADMIN_USER` / `ADMIN_PASSWORD` | Credenciais iniciais do gestor da SBM |
| **Render (Backend)** | `TV_READ_TOKEN` | Token fixo de leitura da TV (ex.: `sbm_tv_2026_x9k2`) |
| **Render (Backend)** | `FRONTEND_URL` | `https://sbm-kanban.vercel.app` |
| **Render (Backend)** | `TZ` | `America/Fortaleza` |
| **Vercel (Frontend)** | `VITE_API_URL` | `https://sbm-kanban-api.onrender.com` |