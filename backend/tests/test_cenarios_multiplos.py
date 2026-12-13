"""
================================================================================
test_cenarios_multiplos.py — Testes com Várias OPs em Diferentes Status (Etapa T1)
================================================================================
Responsabilidade:
    Simular um cenário realista de fábrica com 15 Ordens de Produção simultâneas
    distribuídas entre FAZER (`a_iniciar`), FAZENDO (`em_producao`) e FEITO
    (`concluida`), combinando:
      - Prazos atrasados, entrega hoje, em atenção (1–3 dias úteis) e em dia
      - Avanços de 0%, 12.5%, 25%, 37.5%, 50%, 62.5%, 75%, 87.5% e 100%
      - OP com 6 peças e observação longa
      - OP com múltiplos anexos PDF
      - Cadastro dinâmico de feriado recalculando dias úteis
      - Reabertura de OP concluída (retorna para `em_producao` e limpa `data_conclusao`)
      - Broadcast SSE simultâneo para múltiplos clientes conectados
================================================================================
"""

import asyncio
from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import exigir_acesso_leitura_tv, exigir_admin, obter_usuario_atual
from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.models import PerfilUsuario, Usuario
from app.realtime import gerenciador_sse
from app.services import calcular_dias_uteis, hoje_local


def _criar_cliente_teste():
    """Inicializa cliente FastAPI conectado a um banco SQLite em memória isolado."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    SessionTeste = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def _override_get_db():
        db = SessionTeste()
        try:
            yield db
        finally:
            db.close()

    usuario_teste = Usuario(
        id=1,
        nome="Admin Teste",
        email="admin@teste.local",
        senha_hash="x",
        perfil=PerfilUsuario.ADMIN.value,
        ativo=True,
    )
    with SessionTeste() as db_init:
        db_init.add(usuario_teste)
        db_init.commit()
        db_init.refresh(usuario_teste)
        db_init.expunge(usuario_teste)
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[obter_usuario_atual] = lambda: usuario_teste
    app.dependency_overrides[exigir_admin] = lambda: usuario_teste
    app.dependency_overrides[exigir_acesso_leitura_tv] = lambda: None
    return TestClient(app)


def _data_para_dias_uteis(hoje: date, alvo_uteis: int) -> date:
    """
    Encontra uma data de entrega que resulte exatamente em `alvo_uteis` dias úteis
    a partir de `hoje`, garantindo que o teste passe em qualquer dia da semana.
    """
    if alvo_uteis == 0:
        return hoje

    passo = 1 if alvo_uteis > 0 else -1
    candidato = hoje + timedelta(days=passo)
    for _ in range(90):
        if calcular_dias_uteis(hoje, candidato, set()) == alvo_uteis:
            return candidato
        candidato += timedelta(days=passo)
    raise AssertionError(f"Não foi possível calcular data para {alvo_uteis} dias úteis.")


def _avancar_etapas(client: TestClient, op_id: int, mapa_setores: dict[str, str]):
    """Aplica o status informado para cada setor desejado via PATCH."""
    ultima_resp = None
    for setor, status in mapa_setores.items():
        ultima_resp = client.patch(
            f"/api/ops/{op_id}/etapas/{setor}",
            json={"status": status},
        )
        assert ultima_resp.status_code == 200, ultima_resp.text
    return ultima_resp.json() if ultima_resp is not None else None


def test_cenario_15_ops_multiplos_status_filtros_e_feriado(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_PDF_DIR", str(tmp_path))
    client = _criar_cliente_teste()

    try:
        hoje = hoje_local()

        def criar(
            codigo: str,
            cliente: str,
            dias_uteis_alvo: int,
            itens: list[dict],
            obs: str | None = None,
        ) -> dict:
            resp = client.post(
                "/api/ops",
                json={
                    "codigo_op": codigo,
                    "cliente": cliente,
                    "data_pedido": (hoje - timedelta(days=10)).isoformat(),
                    "data_entrega": _data_para_dias_uteis(hoje, dias_uteis_alvo).isoformat(),
                    "observacoes": obs,
                    "itens": itens,
                },
            )
            assert resp.status_code == 201, resp.text
            return resp.json()

        # --- Grupo FAZER (a_iniciar, 0% — 4 OPs) ---
        criar("OP-T01", "Neoenergia Cosern", -3, [{"produto": "TAMPÃO T-60", "quantidade": 8}])
        criar("OP-T02", "Cagepa Paraíba", 0, [{"produto": "GRELHA G-40", "quantidade": 12}, {"produto": "QUADRO Q-40", "quantidade": 12}])
        criar("OP-T03", "Prefeitura de Conde", 2, [{"produto": "SBM-600 ESPUMA", "quantidade": 15}], obs="Conferir lote antes da modelagem")
        criar("OP-T04", "Construtora Litoral", 7, [{"produto": "TAMPA D-400", "quantidade": 20}])

        # --- Grupo FAZENDO (em_producao — 7 OPs com avanços variados) ---
        op_t05 = criar("OP-T05", "Energisa PB", -5, [{"produto": "ARCO T-80", "quantidade": 6}])
        op_t05 = _avancar_etapas(client, op_t05["id"], {"modelagem": "em_andamento"})
        assert op_t05["avanco_percentual"] == 12.5

        op_t06 = criar("OP-T06", "Sabesp Regional", -1, [{"produto": "TAMPA FERRO DÚCTIL", "quantidade": 10}])
        op_t06 = _avancar_etapas(client, op_t06["id"], {"modelagem": "concluido", "fusao": "em_andamento"})
        assert op_t06["avanco_percentual"] == 37.5

        op_t07 = criar("OP-T07", "Prefeitura João Pessoa", 0, [{"produto": "GRELHA PLUVIAL", "quantidade": 25}])
        op_t07 = _avancar_etapas(client, op_t07["id"], {"modelagem": "concluido", "fusao": "concluido"})
        assert op_t07["avanco_percentual"] == 50.0

        op_t08 = criar("OP-T08", "Saneago Obras", 1, [{"produto": "ANEL DE AJUSTE", "quantidade": 30}])
        op_t08 = _avancar_etapas(client, op_t08["id"], {"modelagem": "concluido", "fusao": "concluido", "acabamento": "em_andamento"})
        assert op_t08["avanco_percentual"] == 62.5

        op_t09 = criar("OP-T09", "Porto de Suape", 3, [{"produto": "CAIXA PASSAGEM", "quantidade": 4}])
        op_t09 = _avancar_etapas(client, op_t09["id"], {"modelagem": "concluido", "fusao": "concluido", "acabamento": "concluido"})
        assert op_t09["avanco_percentual"] == 75.0

        # OP com 6 peças e observação extensa (87.5%)
        op_t10 = criar(
            "OP-T10",
            "Indústria Nordeste",
            5,
            [
                {"produto": "SBM-600 - ESPUMA", "quantidade": 20},
                {"produto": "SBM-600 - PLUVIAL", "quantidade": 15},
                {"produto": "SBM-800 - REFORÇADA", "quantidade": 10},
                {"produto": "ANEL NIVELADOR 600", "quantidade": 20},
                {"produto": "PARAFUSO INOX TRAVA", "quantidade": 40},
                {"produto": "ITEM-EXTRA-6 ESPECIAL", "quantidade": 5},
            ],
            obs="Observação completa para garantir que nenhum detalhe ou peça seja cortado na tela.",
        )
        op_t10 = _avancar_etapas(
            client,
            op_t10["id"],
            {
                "modelagem": "concluido",
                "fusao": "concluido",
                "acabamento": "concluido",
                "pintura": "em_andamento",
            },
        )
        assert op_t10["avanco_percentual"] == 87.5

        # OP com 2 PDFs anexados (25%)
        op_t11 = criar("OP-T11", "Engenharia Atlântico", 10, [{"produto": "TAMPÃO ARTICULADO", "quantidade": 14}])
        _avancar_etapas(client, op_t11["id"], {"modelagem": "concluido"})
        pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"
        for nome in ("desenho_peca_a.pdf", "desenho_peca_b.pdf"):
            r_pdf = client.post(
                f"/api/ops/{op_t11['id']}/anexos",
                files={"arquivo": (nome, pdf_bytes, "application/pdf")},
            )
            assert r_pdf.status_code == 201
        op_t11_atualizada = client.get(f"/api/ops/{op_t11['id']}").json()
        assert op_t11_atualizada["total_anexos"] == 2
        assert op_t11_atualizada["possui_anexo"] is True

        # --- Grupo FEITO (concluida, 100% — 4 OPs) ---
        for idx, prazo in enumerate((4, 6, -2, 8), start=12):
            op_c = criar(f"OP-T{idx}", f"Cliente Concluído {idx}", prazo, [{"produto": f"PEÇA C-{idx}", "quantidade": idx}])
            op_c = _avancar_etapas(
                client,
                op_c["id"],
                {
                    "modelagem": "concluido",
                    "fusao": "concluido",
                    "acabamento": "concluido",
                    "pintura": "concluido",
                },
            )
            assert op_c["status_macro"] == "concluida"
            assert op_c["avanco_percentual"] == 100.0
            assert op_c["data_conclusao"] is not None

        # 1. Valida listagem completa e ordenação por data_entrega ASC
        todas = client.get("/api/ops").json()
        assert len(todas) == 15
        datas_entrega = [o["data_entrega"] for o in todas]
        assert datas_entrega == sorted(datas_entrega)

        # 2. Valida filtros por status_macro e busca por peça específica
        assert len(client.get("/api/ops", params={"status_macro": "a_iniciar"}).json()) == 4
        assert len(client.get("/api/ops", params={"status_macro": "em_producao"}).json()) == 7
        assert len(client.get("/api/ops", params={"status_macro": "concluida"}).json()) == 4

        busca_peca = client.get("/api/ops", params={"busca": "ITEM-EXTRA-6"}).json()
        assert len(busca_peca) == 1
        assert busca_peca[0]["codigo_op"] == "OP-T10"
        assert len(busca_peca[0]["itens"]) == 6

        # 3. Valida endpoint /api/painel/tv (somente as 11 ativas; concluídas não entram como atrasadas)
        painel = client.get("/api/painel/tv").json()
        assert painel["resumo"]["total_ativas"] == 11
        assert painel["resumo"]["atrasadas"] == 3  # OP-T05 (-5), OP-T01 (-3), OP-T06 (-1)
        assert painel["resumo"]["entrega_hoje"] == 2  # OP-T02, OP-T07
        assert painel["resumo"]["em_atencao"] == 3  # OP-T08 (1d), OP-T03 (2d), OP-T09 (3d)
        assert painel["resumo"]["em_dia"] == 3  # OP-T10 (5d), OP-T04 (7d), OP-T11 (10d)
        assert painel["ordens"][0]["codigo_op"] == "OP-T05"

        # 4. Reabre a OP-T15 e verifica volta para em_producao + limpeza de data_conclusao
        op_t15 = next(o for o in todas if o["codigo_op"] == "OP-T15")
        op_t15_reaberta = _avancar_etapas(client, op_t15["id"], {"pintura": "em_andamento"})
        assert op_t15_reaberta["status_macro"] == "em_producao"
        assert op_t15_reaberta["avanco_percentual"] == 87.5
        assert op_t15_reaberta["data_conclusao"] is None
        assert len(client.get("/api/ops", params={"status_macro": "concluida"}).json()) == 3

        # 5. Cadastra feriado no próximo dia útil e comprova redução automática do saldo da OP-T04
        proximo_dia_util = _data_para_dias_uteis(hoje, 1)
        r_fer = client.post(
            "/api/feriados",
            json={"data": proximo_dia_util.isoformat(), "descricao": "Feriado Teste Conde"},
        )
        assert r_fer.status_code == 201

        op_t04_depois = next(o for o in client.get("/api/ops").json() if o["codigo_op"] == "OP-T04")
        assert op_t04_depois["dias_uteis_restantes"] == 6
    finally:
        app.dependency_overrides.clear()


def test_sse_broadcast_multiplos_clientes():
    """Garante que múltiplos painéis conectados simultaneamente recebam todos os eventos."""

    async def _executar():
        async with (
            gerenciador_sse.conectar() as fila_tv_1,
            gerenciador_sse.conectar() as fila_tv_2,
            gerenciador_sse.conectar() as fila_op,
        ):
            gerenciador_sse.publicar("op_criada", {"op_id": 101})
            gerenciador_sse.publicar("etapa_atualizada", {"op_id": 101, "setor": "modelagem"})

            for fila in (fila_tv_1, fila_tv_2, fila_op):
                msg1 = await asyncio.wait_for(fila.get(), timeout=1.0)
                msg2 = await asyncio.wait_for(fila.get(), timeout=1.0)
                assert "event: op_criada" in msg1
                assert '"op_id": 101' in msg1
                assert "event: etapa_atualizada" in msg2
                assert '"setor": "modelagem"' in msg2

    asyncio.run(_executar())
