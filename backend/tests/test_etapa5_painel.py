"""
================================================================================
test_etapa5_painel.py — Testes da Etapa 5 (Endpoint /api/painel e Feriados na TV)
================================================================================
Valida:
    1. `GET /api/painel` responde 200 sem token JWT (leitura pública da TV),
       entregando todas as OPs (`a_iniciar`, `em_producao` e `concluida`),
       lista de feriados e `dias_uteis_atencao` em um único payload leve.
    2. `GET /api/feriados` permite leitura pública para o cache da TV, enquanto
       `POST` e `DELETE` continuam bloqueados (401/403) sem JWT de administrador.
================================================================================
"""

from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.seed import seed_admin


def _criar_cliente_etapa5():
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

    with SessionTeste() as db_init:
        seed_admin(db_init)

    def _override_get_db():
        db = SessionTeste()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    return TestClient(app)


def test_snapshot_painel_keepalive_e_leitura_publica_feriados():
    client = _criar_cliente_etapa5()
    try:
        hoje = date.today()
        entrega = (hoje + timedelta(days=5)).isoformat()

        # Login como admin para cadastrar feriado e OPs
        r_login = client.post(
            "/api/auth/login",
            json={
                "email": settings.admin_login_inicial,
                "senha": settings.admin_senha_inicial,
            },
        )
        assert r_login.status_code == 200
        headers_admin = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

        # Cadastra feriado municipal de Conde-PB
        r_fer = client.post(
            "/api/feriados",
            headers=headers_admin,
            json={"data": "2026-11-18", "descricao": "Emancipação Política de Conde"},
        )
        assert r_fer.status_code == 201

        # Cria OP 1 (permanecerá a_iniciar) e OP 2 (será concluída 100%)
        r_op1 = client.post(
            "/api/ops",
            headers=headers_admin,
            json={
                "codigo_op": "OP-TV01",
                "cliente": "Neoenergia",
                "data_pedido": hoje.isoformat(),
                "data_entrega": entrega,
                "itens": [{"produto": "TAMPÃO T-80", "quantidade": 10}],
            },
        )
        assert r_op1.status_code == 201

        r_op2 = client.post(
            "/api/ops",
            headers=headers_admin,
            json={
                "codigo_op": "OP-TV02",
                "cliente": "Cagepa",
                "data_pedido": hoje.isoformat(),
                "data_entrega": entrega,
                "itens": [{"produto": "GRELHA SBM-600", "quantidade": 4}],
            },
        )
        assert r_op2.status_code == 201
        op2_id = r_op2.json()["id"]

        for setor in ("modelagem", "fusao", "acabamento", "pintura"):
            assert (
                client.patch(
                    f"/api/ops/{op2_id}/etapas/{setor}",
                    headers=headers_admin,
                    json={"status": "concluido"},
                ).status_code
                == 200
            )

        # Sem qualquer token de autenticação, a TV consulta GET /api/painel (polling 30s)
        r_painel = client.get("/api/painel")
        assert r_painel.status_code == 200
        dados = r_painel.json()
        assert "atualizado_em" in dados
        assert dados["dias_uteis_atencao"] == settings.DIAS_UTEIS_ATENCAO
        assert len(dados["feriados"]) == 1
        assert dados["feriados"][0]["data"] == "2026-11-18"

        # Deve incluir tanto OPs ativas quanto concluídas (para as 3 colunas FAZER/FAZENDO/FEITO)
        codigos = {op["codigo_op"]: op["status_macro"] for op in dados["ordens"]}
        assert codigos == {"OP-TV01": "a_iniciar", "OP-TV02": "concluida"}

        # GET /api/feriados também funciona sem token, mas escrita exige admin
        assert client.get("/api/feriados").status_code == 200
        assert (
            client.post(
                "/api/feriados",
                json={"data": "2026-12-25", "descricao": "Natal"},
            ).status_code
            == 401
        )
        assert client.delete("/api/feriados/2026-11-18").status_code == 401
    finally:
        app.dependency_overrides.clear()
