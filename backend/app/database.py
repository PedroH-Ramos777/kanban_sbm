"""
================================================================================
database.py — Conexão SQLAlchemy 2.0 e Sessão do Banco de Dados
================================================================================
Responsabilidade:
    Configurar o `engine`, a fábrica de sessões (`SessionLocal`), a classe base
    dos modelos (`Base`) e a dependência `get_db` usada nas rotas do FastAPI.

Onde alterar:
    Normalmente não precisa ser editado; a URL do banco vem de `config.py` (.env).
================================================================================
"""

from collections.abc import Generator
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


def _criar_engine(database_url: str):
    """
    Cria o engine do SQLAlchemy ajustando opções conforme o driver.
    - Para SQLite (usado em testes locais sem Postgres): habilita Foreign Keys
      e desativa `check_same_thread` para funcionar com o FastAPI.
    - Para PostgreSQL (produção): ativa `pool_pre_ping` para reconectar caso
      o banco reinicie na rede da fábrica.
    """
    if database_url.startswith("sqlite"):
        engine_criado = create_engine(
            database_url,
            connect_args={"check_same_thread": False},
        )

        # No SQLite, chaves estrangeiras (CASCADE) só funcionam com PRAGMA explícito.
        @event.listens_for(engine_criado, "connect")
        def _habilitar_fk_sqlite(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return engine_criado

    opcoes_conexao: dict = {}
    # O Transaction Pooler do Supabase (porta 6543 / PgBouncer) não suporta
    # prepared statements de sessão do psycopg v3.
    if ":6543" in database_url or "pooler.supabase.com" in database_url:
        opcoes_conexao["prepare_threshold"] = None

    return create_engine(
        database_url,
        pool_pre_ping=True,
        connect_args=opcoes_conexao,
    )


engine = _criar_engine(settings.DATABASE_URL)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


class Base(DeclarativeBase):
    """Classe base para todas as tabelas mapeadas em `models.py`."""


def get_db() -> Generator[Session, None, None]:
    """
    Dependência do FastAPI que abre uma sessão do banco por requisição
    e garante o fechamento ao final, mesmo em caso de erro.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
