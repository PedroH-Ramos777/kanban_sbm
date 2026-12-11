"""
================================================================================
test_models_seed.py — Validação dos Modelos SQLAlchemy e Seed de Feriados
================================================================================
Garante que:
    1. Todas as 5 tabelas são criadas corretamente.
    2. O seed de feriados popula datas nacionais, estaduais (PB) e de Conde-PB
       sem duplicar registros se executado mais de uma vez (idempotência).
    3. A exclusão de uma OP remove em cascata seus itens, etapas e anexos.
================================================================================
"""

from datetime import date

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import (
    ORDEM_SETORES,
    AnexoOP,
    EtapaOP,
    Feriado,
    ItemOP,
    OrdemProducao,
    StatusEtapa,
)
from app.seed import seed_feriados


def _criar_sessao_teste():
    """Cria um banco SQLite em memória isolado para testes rápidos."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    SessionTeste = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return SessionTeste()


def test_seed_feriados_idempotente():
    db = _criar_sessao_teste()
    try:
        inseridos_primeira = seed_feriados(db, anos=[2026])
        inseridos_segunda = seed_feriados(db, anos=[2026])

        assert inseridos_primeira >= 15
        assert inseridos_segunda == 0

        # Confirma feriado estadual da Paraíba (05/08) e Sexta-Feira Santa de 2026 (03/04)
        pb = db.get(Feriado, date(2026, 8, 5))
        sexta_santa = db.get(Feriado, date(2026, 4, 3))
        assert pb is not None
        assert "Paraíba" in pb.descricao
        assert sexta_santa is not None
    finally:
        db.close()


def test_cascata_exclusao_op():
    db = _criar_sessao_teste()
    try:
        op = OrdemProducao(
            codigo_op="OP-0001",
            cliente="Cliente Teste Ltda",
            data_pedido=date(2026, 12, 1),
            data_entrega=date(2026, 12, 15),
        )
        op.itens.append(ItemOP(produto="SBM-600 - ESPUMA", quantidade=10))
        for setor in ORDEM_SETORES:
            op.etapas.append(EtapaOP(setor=setor.value, status=StatusEtapa.PENDENTE.value))
        op.anexos.append(AnexoOP(nome_original="desenho.pdf", caminho_arquivo="teste.pdf"))

        db.add(op)
        db.commit()

        assert db.query(ItemOP).count() == 1
        assert db.query(EtapaOP).count() == 4
        assert db.query(AnexoOP).count() == 1

        db.delete(op)
        db.commit()

        assert db.query(OrdemProducao).count() == 0
        assert db.query(ItemOP).count() == 0
        assert db.query(EtapaOP).count() == 0
        assert db.query(AnexoOP).count() == 0
    finally:
        db.close()
