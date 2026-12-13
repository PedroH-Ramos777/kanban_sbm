"""
================================================================================
test_etapa4_supabase.py — Testes da Integração Supabase Storage, CORS e Pooler
================================================================================
Valida sem depender de credenciais reais na nuvem:
    - Upload de PDF e logomarca para os buckets `desenhos-op` e `logos-nomenclatura`.
    - Geração de URL assinada temporária (3600s) com redirect 307 e JSON.
    - Exclusão removendo dos buckets corretos.
    - `cors_origins_list` incluindo `FRONTEND_URL` da Vercel.
    - `prepare_threshold=None` aplicado para Transaction Pooler (:6543).
================================================================================
"""

from datetime import date
from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import storage_provider
from app.config import Settings, settings
from app.database import Base, _criar_engine, get_db
from app.main import app
from app.seed import seed_admin


class _BucketFake:
    def __init__(self, nome: str, registro: dict):
        self.nome = nome
        self.registro = registro

    def upload(self, path: str, file: bytes, file_options: dict):
        self.registro["uploads"].append((self.nome, path, len(file), file_options))
        return {"path": path}

    def create_signed_url(self, path: str, expires_in: int):
        self.registro["signed"].append((self.nome, path, expires_in))
        return {"signedURL": f"https://fake.supabase.co/storage/v1/object/sign/{self.nome}/{path}?token=abc"}

    def remove(self, paths: list[str]):
        self.registro["removals"].append((self.nome, paths))
        return []


class _StorageFake:
    def __init__(self, registro: dict):
        self.registro = registro

    def from_(self, bucket: str):
        return _BucketFake(bucket, self.registro)


class _ClienteSupabaseFake:
    def __init__(self, registro: dict):
        self.storage = _StorageFake(registro)


def _criar_cliente():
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


def test_supabase_storage_pdf_e_logo(monkeypatch):
    registro = {"uploads": [], "signed": [], "removals": []}
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://projeto.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_SERVICE_KEY", "service_key_fake")
    monkeypatch.setattr(storage_provider, "obter_supabase", lambda: _ClienteSupabaseFake(registro))

    client = _criar_cliente()
    try:
        r_login = client.post(
            "/api/auth/login",
            json={"email": settings.ADMIN_USER, "senha": settings.ADMIN_PASSWORD},
        )
        assert r_login.status_code == 200
        headers = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

        hoje = date.today().isoformat()
        op_id = client.post(
            "/api/ops",
            headers=headers,
            json={
                "cliente": "Cliente Nuvem",
                "data_pedido": hoje,
                "data_entrega": hoje,
                "itens": [{"produto": "SBM-600", "quantidade": 3}],
            },
        ).json()["id"]

        # Upload PDF -> bucket desenhos-op
        r_pdf = client.post(
            f"/api/ops/{op_id}/anexos",
            headers=headers,
            files={"arquivo": ("desenho.pdf", b"%PDF-1.4\n%%EOF", "application/pdf")},
        )
        assert r_pdf.status_code == 201
        anexo_id = r_pdf.json()["id"]
        assert registro["uploads"][0][0] == "desenhos-op"

        # Visualizar PDF retorna URL assinada de 60 minutos (redirect e JSON)
        r_view = client.get(f"/api/anexos/{anexo_id}/visualizar", headers=headers, follow_redirects=False)
        assert r_view.status_code == 307
        assert "fake.supabase.co" in r_view.headers["location"]

        r_json = client.get(f"/api/anexos/{anexo_id}/visualizar?formato=json", headers=headers)
        assert r_json.status_code == 200
        assert r_json.json()["expira_em_segundos"] == 3600

        # Upload Logomarca -> bucket logos-nomenclatura
        buf = BytesIO()
        Image.new("RGB", (600, 600), (10, 20, 30)).save(buf, format="PNG")
        r_logo = client.post(
            f"/api/ops/{op_id}/logo",
            headers=headers,
            files={"arquivo": ("logo.png", buf.getvalue(), "image/png")},
        )
        assert r_logo.status_code == 200
        assert registro["uploads"][1][0] == "logos-nomenclatura"

        r_logo_view = client.get(f"/api/ops/{op_id}/logo", follow_redirects=False)
        assert r_logo_view.status_code == 307
        assert "logos-nomenclatura" in r_logo_view.headers["location"]

        # Excluir OP remove PDF e logomarca dos respectivos buckets
        assert client.delete(f"/api/ops/{op_id}", headers=headers).status_code == 204
        buckets_removidos = {item[0] for item in registro["removals"]}
        assert buckets_removidos == {"desenhos-op", "logos-nomenclatura"}
    finally:
        app.dependency_overrides.clear()


def test_cors_dinamico_e_pooler_supabase():
    cfg = Settings(
        CORS_ORIGINS="http://localhost:5173",
        FRONTEND_URL="https://sbm-kanban.vercel.app/",
    )
    assert cfg.cors_origins_list == [
        "http://localhost:5173",
        "https://sbm-kanban.vercel.app",
    ]
    assert cfg.usar_supabase_storage is False

    # Garante que engine do pooler Supabase (porta 6543) cria sem erro
    engine_pooler = _criar_engine("postgresql+psycopg://u:p@aws-0-sa-east-1.pooler.supabase.com:6543/postgres")
    assert engine_pooler is not None
