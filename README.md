# Sistema Kanban & Painel de Produção — SBM Fundição

Sistema de gestão à vista em tempo real para o chão de fábrica da **SBM Fundição** (Conde – PB), composto por:
- **Painel TV (`/tv`):** exibição contínua para TV 50–55" com atualização instantânea via SSE e carrossel automático.
- **Tela de Operação (`/operacao`):** cadastro/edição de Ordens de Produção (OP), avanço de etapas por setor, gestão de feriados e visualizador inline de PDFs técnicos.

> Para acompanhar o andamento da construção e continuar de onde parou entre sessões, consulte [`PLANO_EXECUCAO.md`](./PLANO_EXECUCAO.md).
> Para consultar as especificações originais, veja [`guia_de_arquitetura_e_setup_kanban_sbm_fundi_o.md`](./guia_de_arquitetura_e_setup_kanban_sbm_fundi_o.md).

---

## Subindo em Produção (Docker Compose)

1. Copie e ajuste as variáveis de ambiente:
   ```bash
   cp .env.example .env
   ```
2. Construa e inicie os containers (`db`, `backend` e `frontend`):
   ```bash
   docker compose up -d --build
   ```
3. Acesse na rede interna:
   - **Operação:** `http://localhost/operacao` (ou `http://<IP-DO-SERVIDOR>/operacao`)
   - **Painel TV:** `http://localhost/tv` (ou `http://<IP-DO-SERVIDOR>/tv`)

---

## Desenvolvimento Local (Sem Docker)

### Backend (Python 3.12+)
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest
uvicorn app.main:app --reload --port 8000
```

### Frontend (Node 20+)
```powershell
cd frontend
npm install
npm run dev
```
