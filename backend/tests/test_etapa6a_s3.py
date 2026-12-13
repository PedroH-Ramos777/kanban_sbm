"""
================================================================================
test_etapa6a_s3.py — Testes da Etapa 6A (AWS S3 / Lightsail Object Storage)
================================================================================
Valida sem chamar a AWS real (usando mock do cliente boto3 S3):
    1. Upload de PDF envia para `pdfs/<uuid>.pdf` com `application/pdf`,
       `GET /api/anexos/{id}/visualizar` redireciona (307) para URL pré-assinada
       de 3600s (e suporta `?formato=json`), e `DELETE` chama `delete_object`.
    2. Upload de logomarca WEBP envia para `logos/<uuid>.webp` com `image/webp`,
       `GET /api/ops/{id}/logo` redireciona (307) para URL pré-assinada, e
       `DELETE /api/ops/{id}/logo` chama `delete_object`.
    3. `STORAGE_PROVIDER=local` força armazenamento local mesmo se
       `AWS_BUCKET_NAME` estiver preenchido.
================================================================================
"""

from datetime import date
from io import BytesIO
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import storage_provider
from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.seed import seed_admin


def _criar_cliente_s3_teste():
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


def _gerar_png_teste() -> bytes:
    img = Image.new("RGB", (200, 100), color=(234, 88, 12))
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_s3_storage_pdf_e_logo(monkeypatch):
    client = _criar_cliente_s3_teste()
    s3_mock = MagicMock()
    s3_mock.generate_presigned_url.side_effect = (
        lambda _op, Params, ExpiresIn: (
            f"https://{Params['Bucket']}.s3.sa-east-1.amazonaws.com/{Params['Key']}?X-Amz-Expires={ExpiresIn}"
        )
    )

    monkeypatch.setattr(settings, "STORAGE_PROVIDER", "s3")
    monkeypatch.setattr(settings, "AWS_BUCKET_NAME", "sbm-kanban-privado")
    monkeypatch.setattr(settings, "AWS_REGION", "sa-east-1")
    monkeypatch.setattr(storage_provider, "obter_s3", lambda: s3_mock)

    try:
        hoje = date.today().isoformat()
        r_login = client.post(
            "/api/auth/login",
            json={
                "email": settings.admin_login_inicial,
                "senha": settings.admin_senha_inicial,
            },
        )
        assert r_login.status_code == 200
        headers_admin = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

        r_op = client.post(
            "/api/ops",
            headers=headers_admin,
            json={
                "cliente": "Cliente AWS S3",
                "data_pedido": hoje,
                "data_entrega": hoje,
                "itens": [{"produto": "TAMPA T-80", "quantidade": 5}],
            },
        )
        assert r_op.status_code == 201
        op_id = r_op.json()["id"]

        # 1. Upload de PDF -> put_object em pdfs/<nome>.pdf
        r_pdf = client.post(
            f"/api/ops/{op_id}/anexos",
            headers=headers_admin,
            files={"arquivo": ("desenho.pdf", b"%PDF-1.4\n%teste-s3\n", "application/pdf")},
        )
        assert r_pdf.status_code == 201
        anexo_id = r_pdf.json()["id"]

        chamada_pdf = s3_mock.put_object.call_args_list[0].kwargs
        assert chamada_pdf["Bucket"] == "sbm-kanban-privado"
        assert chamada_pdf["Key"].startswith("pdfs/")
        assert chamada_pdf["Key"].endswith(".pdf")
        assert chamada_pdf["ContentType"] == "application/pdf"

        # Visualização retorna 307 para URL pré-assinada de 3600s + ?formato=json
        r_vis = client.get(
            f"/api/anexos/{anexo_id}/visualizar",
            headers=headers_admin,
            follow_redirects=False,
        )
        assert r_vis.status_code == 307
        assert "sbm-kanban-privado.s3.sa-east-1.amazonaws.com/pdfs/" in r_vis.headers["location"]
        assert "X-Amz-Expires=3600" in r_vis.headers["location"]

        r_json = client.get(
            f"/api/anexos/{anexo_id}/visualizar?formato=json",
            headers=headers_admin,
        )
        assert r_json.status_code == 200
        assert r_json.json()["expira_em_segundos"] == 3600

        # 2. Upload de Logomarca WEBP -> put_object em logos/<nome>.webp
        r_logo = client.post(
            f"/api/ops/{op_id}/logo",
            headers=headers_admin,
            files={"arquivo": ("cliente.png", _gerar_png_teste(), "image/png")},
        )
        assert r_logo.status_code == 200
        assert r_logo.json()["possui_logo"] is True

        chamada_logo = s3_mock.put_object.call_args_list[1].kwargs
        assert chamada_logo["Bucket"] == "sbm-kanban-privado"
        assert chamada_logo["Key"].startswith("logos/")
        assert chamada_logo["Key"].endswith(".webp")
        assert chamada_logo["ContentType"] == "image/webp"

        r_logo_get = client.get(f"/api/ops/{op_id}/logo", follow_redirects=False)
        assert r_logo_get.status_code == 307
        assert "/logos/" in r_logo_get.headers["location"]

        # 3. Remoção de PDF e logo disparam delete_object no bucket
        assert client.delete(f"/api/anexos/{anexo_id}", headers=headers_admin).status_code == 204
        assert client.delete(f"/api/ops/{op_id}/logo", headers=headers_admin).status_code == 200
        assert s3_mock.delete_object.call_count == 2
        chaves_removidas = [c.kwargs["Key"] for c in s3_mock.delete_object.call_args_list]
        assert any(k.startswith("pdfs/") for k in chaves_removidas)
        assert any(k.startswith("logos/") for k in chaves_removidas)
    finally:
        app.dependency_overrides.clear()


def test_storage_provider_local_tem_precedencia(monkeypatch):
    monkeypatch.setattr(settings, "AWS_BUCKET_NAME", "bucket-qualquer")
    monkeypatch.setattr(settings, "STORAGE_PROVIDER", "")
    assert settings.provedor_storage_ativo == "s3"
    assert settings.usar_s3_storage is True
    assert settings.usar_storage_nuvem is True

    monkeypatch.setattr(settings, "STORAGE_PROVIDER", "local")
    assert settings.provedor_storage_ativo == "local"
    assert settings.usar_s3_storage is False
    assert settings.usar_storage_nuvem is False
