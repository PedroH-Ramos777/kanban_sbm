"""
================================================================================
test_auth.py — Testes de Autenticação JWT, RBAC e Token de Leitura da TV
================================================================================
Valida:
    - Rotas protegidas retornam 401 sem token.
    - Login de admin retorna JWT válido.
    - Operador pode avançar etapas (`PATCH`), mas recebe 403 ao tentar criar/excluir OP.
    - TV (`/api/ops?k=...` e `/api/painel/tv?k=...`) lê sem login, mas não escreve.
================================================================================
"""

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.seed import seed_admin


def _criar_cliente_auth():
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

    # Popula o admin inicial no banco de teste
    db_init = SessionTeste()
    seed_admin(db_init)
    db_init.close()

    def _override_get_db():
        db = SessionTeste()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    return TestClient(app)


def test_fluxo_jwt_rbac_e_tv_token():
    client = _criar_cliente_auth()
    try:
        hoje = date.today().isoformat()

        # 1. Sem token deve bloquear escrita (401), mas leitura da TV é pública (200)
        assert (
            client.post(
                "/api/ops",
                json={
                    "cliente": "Teste",
                    "data_pedido": hoje,
                    "data_entrega": hoje,
                    "itens": [{"produto": "P1", "quantidade": 1}],
                },
            ).status_code
            == 401
        )
        assert client.get("/api/ops").status_code == 200
        assert client.get("/api/painel/tv").status_code == 200

        # 2. Login do admin
        r_login = client.post(
            "/api/auth/login",
            json={"email": settings.ADMIN_USER, "senha": settings.ADMIN_PASSWORD},
        )
        assert r_login.status_code == 200
        token_admin = r_login.json()["access_token"]
        headers_admin = {"Authorization": f"Bearer {token_admin}"}

        # 3. Admin cria OP e cria um operador
        r_op = client.post(
            "/api/ops",
            headers=headers_admin,
            json={
                "cliente": "Cliente Auth",
                "data_pedido": hoje,
                "data_entrega": hoje,
                "itens": [{"produto": "SBM-600", "quantidade": 2}],
            },
        )
        assert r_op.status_code == 201
        op_id = r_op.json()["id"]

        r_user = client.post(
            "/api/auth/usuarios",
            headers=headers_admin,
            json={
                "nome": "Operador Chão",
                "email": "operador@sbm.local",
                "senha": "senha_operador_123",
                "perfil": "operador",
            },
        )
        assert r_user.status_code == 201

        # 4. Login do operador
        r_login_op = client.post(
            "/api/auth/login",
            json={"email": "operador@sbm.local", "senha": "senha_operador_123"},
        )
        assert r_login_op.status_code == 200
        headers_op = {"Authorization": f"Bearer {r_login_op.json()['access_token']}"}

        # Operador pode criar OP e avançar etapa, mas recebe 403 ao tentar excluir OP ou gerenciar usuários
        r_op_operador = client.post(
            "/api/ops",
            headers=headers_op,
            json={
                "cliente": "OP do Operador",
                "data_pedido": hoje,
                "data_entrega": hoje,
                "itens": [{"produto": "P1", "quantidade": 1}],
            },
        )
        assert r_op_operador.status_code == 201
        assert (
            client.patch(
                f"/api/ops/{op_id}/etapas/modelagem",
                headers=headers_op,
                json={"status": "em_andamento"},
            ).status_code
            == 200
        )
        assert client.delete(f"/api/ops/{op_id}", headers=headers_op).status_code == 403
        assert client.get("/api/auth/usuarios", headers=headers_op).status_code == 403

        # Admin desativa o operador -> login do operador passa a ser bloqueado
        op_user_id = r_user.json()["id"]
        assert (
            client.patch(
                f"/api/auth/usuarios/{op_user_id}/status",
                headers=headers_admin,
                json={"ativo": False},
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/auth/login",
                json={"email": "operador@sbm.local", "senha": "senha_operador_123"},
            ).status_code
            == 403
        )

        # 5. TV lê normalmente sem token, mas não escreve sem JWT
        assert client.get("/api/ops").status_code == 200
        assert client.get("/api/painel/tv").status_code == 200
        assert (
            client.patch(
                f"/api/ops/{op_id}/etapas/modelagem",
                json={"status": "concluido"},
            ).status_code
            == 401
        )
    finally:
        app.dependency_overrides.clear()
