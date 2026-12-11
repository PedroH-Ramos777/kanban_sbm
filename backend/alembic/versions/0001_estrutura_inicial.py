"""Estrutura inicial do Kanban SBM Fundição

Revision ID: 0001_estrutura_inicial
Revises:
Create Date: 2026-12-11 00:55:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Identificadores de revisão usados pelo Alembic
revision: str = "0001_estrutura_inicial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Cria as 5 tabelas iniciais do sistema Kanban SBM Fundição."""
    op.create_table(
        "feriados",
        sa.Column("data", sa.Date(), nullable=False),
        sa.Column("descricao", sa.String(length=160), nullable=False),
        sa.PrimaryKeyConstraint("data"),
    )

    op.create_table(
        "ordens_producao",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("codigo_op", sa.String(length=40), nullable=False),
        sa.Column("cliente", sa.String(length=180), nullable=False),
        sa.Column("data_pedido", sa.Date(), nullable=False),
        sa.Column("data_entrega", sa.Date(), nullable=False),
        sa.Column("data_conclusao", sa.Date(), nullable=True),
        sa.Column("observacoes", sa.Text(), nullable=True),
        sa.Column("status_macro", sa.String(length=30), nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ordens_producao_id", "ordens_producao", ["id"], unique=False)
    op.create_index("ix_ordens_producao_codigo_op", "ordens_producao", ["codigo_op"], unique=True)
    op.create_index("ix_ordens_producao_cliente", "ordens_producao", ["cliente"], unique=False)
    op.create_index("ix_ordens_producao_data_entrega", "ordens_producao", ["data_entrega"], unique=False)
    op.create_index("ix_ordens_producao_status_macro", "ordens_producao", ["status_macro"], unique=False)

    op.create_table(
        "anexos_op",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("op_id", sa.Integer(), nullable=False),
        sa.Column("nome_original", sa.String(length=255), nullable=False),
        sa.Column("caminho_arquivo", sa.String(length=500), nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["op_id"], ["ordens_producao.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_anexos_op_id", "anexos_op", ["id"], unique=False)
    op.create_index("ix_anexos_op_op_id", "anexos_op", ["op_id"], unique=False)

    op.create_table(
        "etapas_op",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("op_id", sa.Integer(), nullable=False),
        sa.Column("setor", sa.String(length=30), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["op_id"], ["ordens_producao.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("op_id", "setor", name="uq_etapa_op_setor"),
    )
    op.create_index("ix_etapas_op_id", "etapas_op", ["id"], unique=False)
    op.create_index("ix_etapas_op_op_id", "etapas_op", ["op_id"], unique=False)

    op.create_table(
        "itens_op",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("op_id", sa.Integer(), nullable=False),
        sa.Column("produto", sa.String(length=200), nullable=False),
        sa.Column("quantidade", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["op_id"], ["ordens_producao.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_itens_op_id", "itens_op", ["id"], unique=False)
    op.create_index("ix_itens_op_op_id", "itens_op", ["op_id"], unique=False)


def downgrade() -> None:
    """Remove todas as tabelas criadas na revisão inicial."""
    op.drop_index("ix_itens_op_op_id", table_name="itens_op")
    op.drop_index("ix_itens_op_id", table_name="itens_op")
    op.drop_table("itens_op")

    op.drop_index("ix_etapas_op_op_id", table_name="etapas_op")
    op.drop_index("ix_etapas_op_id", table_name="etapas_op")
    op.drop_table("etapas_op")

    op.drop_index("ix_anexos_op_op_id", table_name="anexos_op")
    op.drop_index("ix_anexos_op_id", table_name="anexos_op")
    op.drop_table("anexos_op")

    op.drop_index("ix_ordens_producao_status_macro", table_name="ordens_producao")
    op.drop_index("ix_ordens_producao_data_entrega", table_name="ordens_producao")
    op.drop_index("ix_ordens_producao_cliente", table_name="ordens_producao")
    op.drop_index("ix_ordens_producao_codigo_op", table_name="ordens_producao")
    op.drop_index("ix_ordens_producao_id", table_name="ordens_producao")
    op.drop_table("ordens_producao")

    op.drop_table("feriados")
