"""
================================================================================
test_api.py — Testes de Integração da API REST e Painel TV
================================================================================
Valida o ciclo completo das rotas HTTP com banco SQLite temporário isolado:
    - /api/health
    - Criação, listagem, filtro, edição e exclusão de OPs
    - Atualização de etapas até 100% (mudança automática para `concluida`)
    - Retorno do `/api/painel/tv` (apenas OPs ativas, ordenadas por entrega)
    - CRUD de feriados
================================================================================
"""

from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import exigir_acesso_leitura_tv, exigir_admin, obter_usuario_atual
from app.database import Base, get_db
from app.main import app
from app.models import PerfilUsuario, Usuario


def _criar_cliente_teste():
    """Configura TestClient com banco SQLite em memória isolado por teste."""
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


def test_healthcheck():
    client = _criar_cliente_teste()
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    app.dependency_overrides.clear()


def test_fluxo_completo_op_etapas_e_painel_tv():
    client = _criar_cliente_teste()
    try:
        hoje = date.today()
        entrega_urgente = (hoje - timedelta(days=2)).isoformat()
        entrega_futura = (hoje + timedelta(days=10)).isoformat()

        # 1. Cria OP sem codigo_op para testar geração automática (OP-0001)
        resp_op1 = client.post(
            "/api/ops",
            json={
                "cliente": "Construtora Paraíba",
                "data_pedido": hoje.isoformat(),
                "data_entrega": entrega_futura,
                "observacoes": "Priorizar acabamento",
                "itens": [{"produto": "SBM-600 - ESPUMA", "quantidade": 5}],
            },
        )
        assert resp_op1.status_code == 201
        op1 = resp_op1.json()
        assert op1["codigo_op"] == "OP-0001"
        assert op1["status_macro"] == "a_iniciar"
        assert op1["avanco_percentual"] == 0.0
        assert len(op1["etapas"]) == 4

        # 2. Cria OP atrasada com código manual
        resp_op2 = client.post(
            "/api/ops",
            json={
                "codigo_op": "OP-0099",
                "cliente": "Prefeitura de Conde",
                "data_pedido": (hoje - timedelta(days=10)).isoformat(),
                "data_entrega": entrega_urgente,
                "itens": [{"produto": "TAMPÃO T-80", "quantidade": 12}],
            },
        )
        assert resp_op2.status_code == 201

        # Código duplicado deve retornar 409
        resp_dup = client.post(
            "/api/ops",
            json={
                "codigo_op": "op-0099",
                "cliente": "Outro",
                "data_pedido": hoje.isoformat(),
                "data_entrega": entrega_futura,
                "itens": [{"produto": "Item X", "quantidade": 1}],
            },
        )
        assert resp_dup.status_code == 409

        # 3. Painel TV deve trazer OP-0099 (atrasada) antes da OP-0001
        resp_tv = client.get("/api/painel/tv")
        assert resp_tv.status_code == 200
        tv = resp_tv.json()
        assert tv["resumo"]["total_ativas"] == 2
        assert tv["resumo"]["atrasadas"] == 1
        assert tv["ordens"][0]["codigo_op"] == "OP-0099"
        assert tv["ordens"][0]["semaforo"]["nivel"] == "atrasado"

        # 4. Avança etapas da OP-0001 até 100%
        op1_id = op1["id"]
        r = client.patch(f"/api/ops/{op1_id}/etapas/modelagem", json={"status": "em_andamento"})
        assert r.status_code == 200
        assert r.json()["avanco_percentual"] == 12.5
        assert r.json()["status_macro"] == "em_producao"

        for setor in ("modelagem", "fusao", "acabamento", "pintura"):
            r = client.patch(f"/api/ops/{op1_id}/etapas/{setor}", json={"status": "concluido"})
            assert r.status_code == 200

        op1_final = r.json()
        assert op1_final["avanco_percentual"] == 100.0
        assert op1_final["status_macro"] == "concluida"
        assert op1_final["data_conclusao"] is not None

        # 5. OP concluída sai do Painel TV automaticamente
        tv_depois = client.get("/api/painel/tv").json()
        assert tv_depois["resumo"]["total_ativas"] == 1
        assert tv_depois["ordens"][0]["codigo_op"] == "OP-0099"

        # 6. Filtro de busca encontra por produto
        busca = client.get("/api/ops", params={"busca": "T-80"}).json()
        assert len(busca) == 1
        assert busca[0]["codigo_op"] == "OP-0099"

        # 7. Edita OP-0099 e depois exclui
        edit = client.put(
            f"/api/ops/{tv_depois['ordens'][0]['id']}",
            json={
                "codigo_op": "OP-0099",
                "cliente": "Prefeitura de Conde - Atualizado",
                "data_pedido": (hoje - timedelta(days=10)).isoformat(),
                "data_entrega": entrega_futura,
                "observacoes": "Reagendada",
                "itens": [{"produto": "TAMPÃO T-80", "quantidade": 20}],
            },
        )
        assert edit.status_code == 200
        assert edit.json()["itens"][0]["quantidade"] == 20

        delete_resp = client.delete(f"/api/ops/{op1_id}")
        assert delete_resp.status_code == 204
        assert client.get(f"/api/ops/{op1_id}").status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_crud_feriados():
    client = _criar_cliente_teste()
    try:
        r1 = client.post(
            "/api/feriados",
            json={"data": "2026-11-18", "descricao": "Emancipação de Conde"},
        )
        assert r1.status_code == 201

        r_dup = client.post(
            "/api/feriados",
            json={"data": "2026-11-18", "descricao": "Duplicado"},
        )
        assert r_dup.status_code == 409

        lista = client.get("/api/feriados").json()
        assert len(lista) == 1

        r_del = client.delete("/api/feriados/2026-11-18")
        assert r_del.status_code == 204
        assert client.get("/api/feriados").json() == []
    finally:
        app.dependency_overrides.clear()
