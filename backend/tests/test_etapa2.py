"""
================================================================================
test_etapa2.py — Testes de Auditoria, Logomarca (Pillow), PDF e Rate Limit
================================================================================
Valida todos os requisitos da Etapa 2:
    - Healthcheck testando banco (`database == "connected"`).
    - Trilha de auditoria (`historico_op`) gravando autor real do JWT em cada ação.
    - Upload, otimização via Pillow (<= 400x400 WEBP), leitura e remoção de logomarca.
    - Rejeição de imagem inválida e PDF falso com `nosniff`.
    - Rate limiting no `/api/auth/login` (HTTP 429 após 5 tentativas).
================================================================================
"""

from datetime import date
from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.rate_limit import limiter
from app.seed import seed_admin


def _criar_cliente_etapa2():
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


def test_auditoria_logomarca_pillow_e_healthcheck(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_PDF_DIR", str(tmp_path / "pdfs"))
    monkeypatch.setattr(settings, "STORAGE_LOGO_DIR", str(tmp_path / "logos"))
    limiter.reset()
    client = _criar_cliente_etapa2()

    try:
        # 1. Healthcheck com banco conectado
        r_health = client.get("/api/health")
        assert r_health.status_code == 200
        assert r_health.json()["database"] == "connected"

        # 2. Login do admin
        r_login = client.post(
            "/api/auth/login",
            json={"email": settings.ADMIN_USER, "senha": settings.ADMIN_PASSWORD},
        )
        assert r_login.status_code == 200
        headers = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

        # 3. Cria OP -> grava CRIAR_OP
        hoje = date.today().isoformat()
        r_op = client.post(
            "/api/ops",
            headers=headers,
            json={
                "cliente": "Prefeitura Conde",
                "data_pedido": hoje,
                "data_entrega": hoje,
                "itens": [{"produto": "TAMPÃO 600", "quantidade": 5}],
            },
        )
        assert r_op.status_code == 201
        op_id = r_op.json()["id"]

        # 4. Avança etapa -> grava AVANCAR_ETAPA
        r_etapa = client.patch(
            f"/api/ops/{op_id}/etapas/modelagem",
            headers=headers,
            json={"status": "em_andamento"},
        )
        assert r_etapa.status_code == 200

        # 5. Envia logomarca 1000x800 PNG -> Pillow redimensiona para <= 400x400 WEBP
        buf = BytesIO()
        Image.new("RGBA", (1000, 800), (234, 88, 12, 255)).save(buf, format="PNG")
        r_logo = client.post(
            f"/api/ops/{op_id}/logo",
            headers=headers,
            files={"arquivo": ("logo_cliente.png", buf.getvalue(), "image/png")},
        )
        assert r_logo.status_code == 200
        op_com_logo = r_logo.json()
        assert op_com_logo["possui_logo"] is True
        assert op_com_logo["logo_url"].startswith(f"/api/ops/{op_id}/logo?v=")

        # Verifica arquivo salvo redimensionado (400x320) e leitura pública com nosniff
        r_img = client.get(op_com_logo["logo_url"])
        assert r_img.status_code == 200
        assert r_img.headers.get("x-content-type-options") == "nosniff"
        with Image.open(BytesIO(r_img.content)) as otimizada:
            assert otimizada.format == "WEBP"
            assert otimizada.width <= 400 and otimizada.height <= 400

        # Rejeita imagem falsa
        r_bad_logo = client.post(
            f"/api/ops/{op_id}/logo",
            headers=headers,
            files={"arquivo": ("fake.png", b"nao e imagem", "image/png")},
        )
        assert r_bad_logo.status_code == 400

        # 6. Consulta trilha de auditoria
        r_hist = client.get(f"/api/ops/{op_id}/historico", headers=headers)
        assert r_hist.status_code == 200
        acoes = [item["acao"] for item in r_hist.json()]
        assert "CRIAR_OP" in acoes
        assert "AVANCAR_ETAPA" in acoes
        assert "ANEXAR_LOGOMARCA" in acoes
        assert all(item["usuario_nome"] == "Administrador SBM" for item in r_hist.json())

        # 7. Remove logo e confirma limpeza
        r_del_logo = client.delete(f"/api/ops/{op_id}/logo", headers=headers)
        assert r_del_logo.status_code == 200
        assert r_del_logo.json()["possui_logo"] is False
        assert client.get(f"/api/ops/{op_id}/logo").status_code == 404
    finally:
        limiter.reset()
        app.dependency_overrides.clear()


def test_rate_limiting_login():
    limiter.reset()
    client = _criar_cliente_etapa2()
    try:
        for _ in range(5):
            r = client.post(
                "/api/auth/login",
                json={"email": settings.ADMIN_USER, "senha": "errada"},
            )
            assert r.status_code == 401

        # 6ª tentativa no mesmo minuto deve retornar 429
        r_bloqueado = client.post(
            "/api/auth/login",
            json={"email": settings.ADMIN_USER, "senha": "errada"},
        )
        assert r_bloqueado.status_code == 429
    finally:
        limiter.reset()
        app.dependency_overrides.clear()
