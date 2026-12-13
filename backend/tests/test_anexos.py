"""
================================================================================
test_anexos.py — Testes de Upload, Validação, Visualização Inline e Exclusão PDF
================================================================================
Valida:
    - Upload de PDF válido vinculado a uma OP.
    - Rejeição de extensão diferente de .pdf e de conteúdo sem cabeçalho %PDF.
    - Rejeição de PDF acima de MAX_PDF_SIZE_MB (HTTP 413).
    - Visualização com `Content-Disposition: inline`.
    - Exclusão removendo o arquivo físico do disco.
================================================================================
"""

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import exigir_acesso_leitura_tv, exigir_admin, obter_usuario_atual
from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.models import PerfilUsuario, Usuario


def _criar_cliente_teste():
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


def _criar_op(client: TestClient) -> int:
    resp = client.post(
        "/api/ops",
        json={
            "cliente": "Cliente PDF Teste",
            "data_pedido": date.today().isoformat(),
            "data_entrega": date.today().isoformat(),
            "itens": [{"produto": "SBM-600", "quantidade": 2}],
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def test_upload_visualizacao_e_exclusao_pdf(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_PDF_DIR", str(tmp_path))
    client = _criar_cliente_teste()
    try:
        op_id = _criar_op(client)
        pdf_falso = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"

        # Upload válido
        resp_up = client.post(
            f"/api/ops/{op_id}/anexos",
            files={"arquivo": ("desenho tampao.pdf", pdf_falso, "application/pdf")},
        )
        assert resp_up.status_code == 201
        anexo = resp_up.json()
        assert anexo["nome_original"] == "desenho tampao.pdf"
        assert len(list(tmp_path.glob("*.pdf"))) == 1

        # OP passa a indicar possui_anexo=True
        op_atualizada = client.get(f"/api/ops/{op_id}").json()
        assert op_atualizada["possui_anexo"] is True
        assert op_atualizada["total_anexos"] == 1

        # Visualização inline
        resp_view = client.get(f"/api/anexos/{anexo['id']}/visualizar")
        assert resp_view.status_code == 200
        assert resp_view.headers["content-type"].startswith("application/pdf")
        assert "inline" in resp_view.headers["content-disposition"]
        assert resp_view.content == pdf_falso

        # Exclusão remove banco e arquivo físico
        resp_del = client.delete(f"/api/anexos/{anexo['id']}")
        assert resp_del.status_code == 204
        assert len(list(tmp_path.glob("*.pdf"))) == 0
    finally:
        app.dependency_overrides.clear()


def test_rejeicoes_upload_pdf(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_PDF_DIR", str(tmp_path))
    client = _criar_cliente_teste()
    try:
        op_id = _criar_op(client)

        # Extensão inválida
        r_ext = client.post(
            f"/api/ops/{op_id}/anexos",
            files={"arquivo": ("imagem.png", b"PNG", "image/png")},
        )
        assert r_ext.status_code == 400

        # Extensão .pdf mas sem cabeçalho %PDF
        r_magic = client.post(
            f"/api/ops/{op_id}/anexos",
            files={"arquivo": ("falso.pdf", b"texto comum", "application/pdf")},
        )
        assert r_magic.status_code == 400

        # Arquivo acima do limite (temporariamente reduzido para 1 MB no teste)
        monkeypatch.setattr(settings, "MAX_PDF_SIZE_MB", 1)
        pdf_grande = b"%PDF-1.4\n" + (b"0" * (1024 * 1024 + 50))
        r_big = client.post(
            f"/api/ops/{op_id}/anexos",
            files={"arquivo": ("grande.pdf", pdf_grande, "application/pdf")},
        )
        assert r_big.status_code == 413
    finally:
        app.dependency_overrides.clear()
